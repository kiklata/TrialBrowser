"""
Infer drug-target links from ClinicalTrials.gov keywords.

Strategy:
  1. Find intervention names that co-occur with mechanism keywords
     (e.g. "ATM inhibitor", "PD-1 inhibitor") in the same trial
  2. Map the keyword mechanism phrase to a gene_symbol in our targets table
  3. Insert drug_targets rows with source='keyword' (confidence < OpenTargets/ChEMBL)
  4. Skip if a higher-confidence link already exists (OpenTargets/ChEMBL)

Confidence hierarchy: opentargets > chembl > keyword
"""
from __future__ import annotations
import logging, re, psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("infer_targets")

DATABASE_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"

# Map keyword pattern fragments → gene symbols / target names
# Format: (regex pattern matching the mechanism phrase) → gene_symbol in targets table
# Ordered by specificity (more specific first)
KEYWORD_TO_GENE: list[tuple[str, str]] = [
    # ATM/DNA damage — must be standalone word or explicit "inhibitor" context
    (r"\batm inhibitor", "ATM"),
    (r"\batm kinase", "ATM"),
    (r"\bserine.protein kinase atm\b", "ATM"),
    (r"\batr inhibitor", "ATR"),
    (r"\batr kinase", "ATR"),
    (r"\bparp-?1 inhibitor", "PARP1"),
    (r"\bparp-?2 inhibitor", "PARP2"),
    (r"\bparp inhibitor", "PARP1"),
    # Oncology kinases — require "inhibitor/agonist" or be standalone abbreviation
    (r"\begfr inhibitor", "EGFR"),
    (r"\bher2 inhibitor", "ERBB2"),
    (r"\bher-2 inhibitor", "ERBB2"),
    (r"\balk inhibitor", "ALK"),
    (r"\bmet inhibitor", "MET"),
    (r"\bret inhibitor", "RET"),
    (r"\bkras inhibitor", "KRAS"),
    (r"\bbraf inhibitor", "BRAF"),
    (r"\bmek inhibitor", "MAP2K1"),
    (r"\bcdk4.?6 inhibitor", "CDK4"),
    (r"\bcdk4 inhibitor", "CDK4"),
    (r"\bcdk6 inhibitor", "CDK6"),
    (r"\bcdk inhibitor", "CDK4"),
    (r"\bbtk inhibitor", "BTK"),
    (r"\bpi3k inhibitor", "PIK3CA"),
    (r"\bmtor inhibitor", "MTOR"),
    (r"\bakt inhibitor", "AKT1"),
    (r"\bflt3 inhibitor", "FLT3"),
    (r"\bflt-3 inhibitor", "FLT3"),
    (r"\bidh1 inhibitor", "IDH1"),
    (r"\bidh-1 inhibitor", "IDH1"),
    (r"\bidh2 inhibitor", "IDH2"),
    (r"\bidh-2 inhibitor", "IDH2"),
    (r"\bhdac inhibitor", "HDAC1"),
    (r"\bbromodomain inhibitor", "BRD4"),
    (r"\bbet inhibitor", "BRD4"),
    (r"\bnotch inhibitor", "NOTCH1"),
    (r"\bsmo inhibitor", "SMO"),
    (r"\bhedgehog inhibitor", "SMO"),
    (r"\bproteasome inhibitor", "PSMA1"),
    # Immunology — checkpoint etc require explicit context
    (r"\bpd-?1 inhibitor", "PDCD1"),
    (r"\bpd-?l1 inhibitor", "CD274"),
    (r"\bctla-?4 inhibitor", "CTLA4"),
    (r"\blag-?3 inhibitor", "LAG3"),
    (r"\btim-?3 inhibitor", "HAVCR2"),
    (r"\btigit inhibitor", "TIGIT"),
    (r"\bcd20 inhibitor", "MS4A1"),
    (r"\bcd38 inhibitor", "CD38"),
    (r"\bcd19 inhibitor", "CD19"),
    (r"\bil-?6 inhibitor", "IL6"),
    (r"\bil-?17 inhibitor", "IL17A"),
    (r"\bil-?23 inhibitor", "IL23A"),
    (r"\btnf inhibitor", "TNF"),
    (r"\bvegf inhibitor", "VEGFA"),
    (r"\bvegfr inhibitor", "FLT1"),
    # Metabolic / endocrine
    (r"\bglp-?1 receptor agonist", "GLP1R"),
    (r"\bglp-?1 agonist", "GLP1R"),
    (r"\bgipr agonist", "GIPR"),
    (r"\bgip receptor agonist", "GIPR"),
    (r"\bsglt-?2 inhibitor", "SLC5A2"),
    (r"\bdpp-?4 inhibitor", "DPP4"),
    (r"\bpcsk-?9 inhibitor", "PCSK9"),
    (r"\bhmgcr inhibitor", "HMGCR"),
    # Neurological
    (r"\bace inhibitor", "ACE"),
    (r"\bssri\b", "SLC6A4"),
    (r"\bsnri\b", "SLC6A4"),
    (r"\bserotonin.noradrenaline reuptake inhibitor", "SLC6A4"),
    (r"\bbeta.?adrenergic.*antagonist", "ADRB2"),
    (r"\bbeta.?blocker", "ADRB2"),
]

# Pre-compile
PATTERNS = [(re.compile(pat, re.IGNORECASE), gene) for pat, gene in KEYWORD_TO_GENE if gene]


def gene_from_keyword(kw: str) -> str | None:
    """Return gene symbol if keyword matches a known mechanism pattern."""
    for pat, gene in PATTERNS:
        if pat.search(kw):
            return gene
    return None


def main():
    conn = psycopg.connect(DATABASE_URL)
    cur = conn.cursor()

    # Load existing drug_targets (chembl_id-based) to avoid overwriting higher-confidence links
    cur.execute("SELECT drug_id, target_id FROM drug_targets")
    existing_links = set(cur.fetchall())

    # Load target gene_symbol -> id map
    cur.execute("SELECT gene_symbol, id FROM targets WHERE gene_symbol IS NOT NULL")
    gene_to_id: dict[str, int] = {r[0]: r[1] for r in cur.fetchall()}

    # Load drug name -> drug_id (from drugs table, all names)
    cur.execute("SELECT d.id, ds.synonym FROM drugs d JOIN drug_synonyms ds ON ds.drug_id = d.id")
    name_to_drug_id: dict[str, int] = {}
    for drug_id, syn in cur.fetchall():
        name_to_drug_id[syn.lower()] = drug_id

    log.info("Loaded %d existing drug_targets, %d targets, %d drug name variants",
             len(existing_links), len(gene_to_id), len(name_to_drug_id))

    # Query: per trial, collect all drug_ids AND all keyword-inferred genes
    # Only link a drug to a gene if NO OTHER curated drug in that trial already has that link
    # (avoids acetaminophen → MTOR in combo trials where everolimus is the real target)
    cur.execute("""
        SELECT i.nct_id, i.name, k.keyword
        FROM interventions i
        JOIN keywords k ON k.nct_id = i.nct_id
        WHERE i.type IN ('DRUG','BIOLOGICAL')
          AND (i.is_noise = FALSE OR i.is_noise IS NULL)
          AND length(i.name) BETWEEN 3 AND 60
        ORDER BY i.nct_id
    """)
    rows = cur.fetchall()
    log.info("Processing %d (trial, drug, keyword) rows…", len(rows))

    # Group by trial: nct_id -> { drug_id -> set, gene -> set }
    from collections import defaultdict
    trial_drugs: dict[str, set[int]] = defaultdict(set)
    trial_genes: dict[str, set[str]] = defaultdict(set)
    trial_drug_gene: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))

    for nct_id, drug_name, keyword in rows:
        gene = gene_from_keyword(keyword)
        drug_id = name_to_drug_id.get(drug_name.lower())
        if not drug_id:
            first = drug_name.split()[0].lower() if ' ' in drug_name else None
            if first:
                drug_id = name_to_drug_id.get(first)
        if gene and drug_id:
            trial_drug_gene[nct_id][gene].add(drug_id)
        if drug_id:
            trial_drugs[nct_id].add(drug_id)
        if gene:
            trial_genes[nct_id].add(gene)

    # For each trial+gene: if exactly 1 drug in that trial is linked to that gene
    # via keyword → allow it. If multiple drugs or the gene is already covered by
    # a curated drug in the trial → skip (keyword is about the curated drug, not the new one)
    new_dt: set[tuple[int, int]] = set()
    skipped_existing = 0
    skipped_ambiguous = 0

    for nct_id, gene_map in trial_drug_gene.items():
        for gene, drug_ids in gene_map.items():
            target_id = gene_to_id.get(gene)
            if not target_id:
                continue
            # Check if any curated drug in this trial already covers this target
            curated_covers = any((did, target_id) in existing_links for did in trial_drugs[nct_id])
            if curated_covers:
                skipped_ambiguous += len(drug_ids)
                continue
            # Only link if exactly 1 drug candidate for this gene in this trial
            if len(drug_ids) == 1:
                drug_id = next(iter(drug_ids))
                pair = (drug_id, target_id)
                if pair in existing_links:
                    skipped_existing += 1
                    continue
                new_dt.add(pair)
            else:
                skipped_ambiguous += len(drug_ids)

    new_links = len(new_dt)

    log.info("Keyword inference: %d new drug_target links to insert", new_links)
    log.info("  skipped (existing): %d, ambiguous/curated-covered: %d",
             skipped_existing, skipped_ambiguous)

    # Insert new links with source='keyword'
    for drug_id, target_id in new_dt:
        cur.execute("""
            INSERT INTO drug_targets (drug_id, target_id, source)
            VALUES (%s, %s, 'keyword')
            ON CONFLICT (drug_id, target_id) DO UPDATE SET source =
                CASE WHEN drug_targets.source = 'curated' THEN 'curated' ELSE 'keyword' END
        """, (drug_id, target_id))

    conn.commit()

    # Final stats
    cur.execute("SELECT COUNT(*) FROM drug_targets")
    log.info("drug_targets table: %d total rows", cur.fetchone()[0])

    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
