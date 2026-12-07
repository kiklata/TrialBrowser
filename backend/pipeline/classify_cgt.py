"""
Classify interventions into CGT (Cell & Gene Therapy) modalities.

Scans the interventions table, matches names against modality patterns
(CAR-T, TCR-T, TIL, NK, CAR-NK, HSC, AAV, Lentiviral, CRISPR, siRNA,
ASO, mRNA, Oncolytic Virus, Other Cell), extracts target antigens for
cell therapies, and records autologous/allogeneic status.

Output table: cgt_annotations (nct_id, intervention_name, modality,
target_antigen, is_autologous). Refreshes mv_cgt afterwards.
"""
from __future__ import annotations
import logging, re, psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("classify_cgt")

DATABASE_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"

# Order matters — more specific patterns first
MODALITY_PATTERNS = [
    # CAR-T
    ('CAR-T', [
        r'chimeric antigen receptor.*t.?cell',
        r'\bcar[-\s]?t\b',
        r'\bcar[-\s]?t cells?\b',
        r'\bcart[-\s]?\d',
        r'\banti[-\s]?\w+[-\s]car[-\s]?t',
        r'car19\b', r'cart19\b',
        r'\bcd\d+[-\s]?car[-\s]?t',
        r'\bcar.*chimeric',
        r'\bcar[-\s]?modified.*t.?cell',
        r'\bt.?cell.*chimeric antigen',
        r'thisCART',
        r'MB-CART',
        r'IM19 CAR',
        r'\baxi[-\s]?cel\b',
        r'axicabtagene',
        r'tisagenlecleucel',
        r'lisocabtagene',
        r'ciltacabtagene',
        r'idecabtagene',
        r'brexucabtagene',
    ]),
    # TCR-T
    ('TCR-T', [
        r'\btcr[-\s]?t\b',
        r'tcr[-\s]?modified.*t.?cell',
        r't.?cell.*receptor.*engineer',
        r'engineered.*tcr',
        r'neoantigen.*tcr',
        r'afami-cel',
        r'afamitresgene',
        r'tebentafusp',
    ]),
    # TIL
    ('TIL', [
        r'\btil\b',
        r'tumor.?infiltrat',
        r'tumour.?infiltrat',
        r'lifileucel',
        r'amtagvi',
    ]),
    # CAR-NK
    ('CAR-NK', [
        r'car[-\s]?nk',
        r'chimeric antigen receptor.*nk',
        r'nk.*chimeric antigen receptor',
    ]),
    # NK cell therapy (after CAR-NK)
    ('NK', [
        r'\bnk cell',
        r'natural killer cell',
        r'\bnk[-\s]cell',
        r'nk92',
    ]),
    # HSC gene therapy (stem cell + gene editing/transduction)
    ('HSC', [
        r'cd34\+.*gene',
        r'gene.*cd34\+',
        r'cd34.*transduced',
        r'transduced.*cd34',
        r'hematopoietic stem.*gene',
        r'gene.*hematopoietic stem',
        r'stem cell.*lentiviral',
        r'lentiviral.*stem cell',
        r'autologous.*transduced.*cd34',
        r'betibeglogene',
        r'lovotibeglogene',
        r'exagamglogene',
        r'omidubicel',
    ]),
    # Oncolytic virus (before AAV to avoid overlap)
    ('Oncolytic Virus', [
        r'oncolytic',
        r'talimogene',
        r'\bt-vec\b',
        r'\btvec\b',
        r'\bh101\b',
        r'cg0070',
        r'cavatak',
        r'pelareorep',
        r'pexastimogene',
        r'oladenovec',
        r'teserpaturev',
        r'nadofaragene',
    ]),
    # AAV gene therapy
    ('AAV', [
        r'\baav\d*[-\s]',
        r'\baav\b(?!.*car)',
        r'\brh\d+[-\s]?aav',
        r'adeno.?associated virus',
        r'scaav',
        r'raav\b',
        r'voretigene',
        r'onasemnogene',
        r'valoctocogene',
        r'etranacogene',
        r'fidanacogene',
        r'benapodocogene',
        r'delandistrogene',
        r'roctavian',
        r'hemgenix',
        r'elevidys',
    ]),
    # CRISPR / gene editing
    ('CRISPR', [
        r'\bcrispr\b',
        r'\bcas9\b',
        r'\bcas12\b',
        r'crispr.?cas',
        r'base edit',
        r'prime edit',
        r'\bzfn\b', r'zinc finger nuclease',
        r'\btalen\b',
        r'exagamglogene',
        r'casgevy',
        r'vertex.*crispr',
        r'exa-cel',
    ]),
    # Lentiviral vector
    ('Lentiviral', [
        r'lentiviral vector',
        r'lentivirus.*vector',
        r'\blv[-\s]?\d',
        r'lenti.*transduced',
        r'retroviral vector',
        r'gammaretroviral',
    ]),
    # siRNA
    ('siRNA', [
        r'\bsirna\b',
        r'small interfering rna',
        r'\brnai\b',
        r'inclisiran',
        r'patisiran',
        r'givosiran',
        r'lumasiran',
        r'vutrisiran',
        r'fitusiran',
        r'nedosiran',
        r'cemdisiran',
        r'cosdosiran',
    ]),
    # ASO (antisense oligonucleotide)
    ('ASO', [
        r'antisense oligonucleotide',
        r'\baso\b(?!.*cao)',
        r'nusinersen',
        r'spinraza',
        r'eteplirsen',
        r'golodirsen',
        r'viltolarsen',
        r'casimersen',
        r'inotersen',
        r'eplontersen',
        r'mipomersen',
        r'volanesorsen',
        r'tofersen',
        r'wainua',
        r'imetelstat',
        r'fomivirsen',
    ]),
    # mRNA therapy (exclude vaccines — keep cancer mRNA vaccines)
    ('mRNA', [
        r'\bmrna\b.*therap',
        r'\bmrna\b.*replac',
        r'\bmrna\b.*encod',
        r'saRNA',
        r'self.?amplifying.*mrna',
        r'mrt5005',
        r'mrna.?4359',
        r'mrna.?1944',
    ]),
    # Other cell therapy (MSC, DC, iPSC-derived, Treg, etc.) — catch-all
    ('Other Cell', [
        r'mesenchymal stem cell',
        r'\bmsc\b',
        r'dendritic cell',
        r'\bdc vaccine\b',
        r'provenge',
        r'sipuleucel',
        r'\btreg\b',
        r'regulatory t.?cell',
        r'\bipsc\b',
        r'induced pluripotent',
        r'car.?mac\b',
        r'car.?mono\b',
        r'car.?treg\b',
        r'islet.*transplant',
        r'pancreatic.*islet',
    ]),
]

# Target antigen extraction from cell-therapy intervention names
TARGET_ANTIGEN_PATTERNS = [
    (r'\bbcma\b', 'BCMA'),
    (r'\btnfrsf17\b', 'BCMA'),
    (r'\bcd19\b', 'CD19'),
    (r'\bcd22\b', 'CD22'),
    (r'\bcd7\b', 'CD7'),
    (r'\bcd30\b', 'CD30'),
    (r'\bcd33\b', 'CD33'),
    (r'\bcd38\b', 'CD38'),
    (r'\bcd70\b', 'CD70'),
    (r'\bcd123\b', 'CD123'),
    (r'\bcd138\b', 'CD138'),
    (r'\bcd5\b', 'CD5'),
    (r'\bcd4\b(?!\d)', 'CD4'),
    (r'\bgprc5d\b', 'GPRC5D'),
    (r'\bfcrl5\b', 'FCRL5'),
    (r'\bgd2\b', 'GD2'),
    (r'\bher2\b', 'HER2'),
    (r'\begfr\b', 'EGFR'),
    (r'\bmsln\b|mesothelin', 'MSLN'),
    (r'\bepcam\b', 'EPCAM'),
    (r'\bmuc1\b', 'MUC1'),
    (r'\bmuc16\b', 'MUC16'),
    (r'\bgpc3\b', 'GPC3'),
    (r'\bcea\b', 'CEA'),
    (r'\bpsma\b', 'PSMA'),
    (r'\bflt3\b', 'FLT3'),
    (r'\bcs1\b|slamf7', 'SLAMF7'),
    (r'\bcs7\b', 'CS7'),
    (r'\bpd[-\s]?l1\b', 'PDL1'),
    (r'\btrop[-\s]?2\b', 'TROP2'),
    (r'\bhgf\b', 'HGF'),
    (r'\btagln2\b', 'TAGLN2'),
]

AUTOLOGOUS_PATTERNS = [re.compile(p, re.IGNORECASE) for p in [r'autolog', r'自体']]
ALLOGENEIC_PATTERNS = [re.compile(p, re.IGNORECASE) for p in
                       [r'allogene', r'allogenic', r'universal', r'off.the.shelf', r'ipsc', r'\bucar', r'allograft']]

COMPILED_MODALITIES = [
    (modality, [re.compile(p, re.IGNORECASE) for p in pats])
    for modality, pats in MODALITY_PATTERNS
]
COMPILED_ANTIGENS = [(re.compile(p, re.IGNORECASE), antigen) for p, antigen in TARGET_ANTIGEN_PATTERNS]

CELL_MODALITIES = {'CAR-T', 'TCR-T', 'NK', 'TIL', 'CAR-NK'}


def classify(name: str) -> tuple[str | None, str | None, bool | None]:
    """Return (modality, target_antigen, is_autologous) for an intervention name."""
    modality = None
    for mod, pats in COMPILED_MODALITIES:
        if any(p.search(name) for p in pats):
            modality = mod
            break
    if not modality:
        return None, None, None

    antigen = None
    if modality in CELL_MODALITIES:
        for pat, antigen_name in COMPILED_ANTIGENS:
            if pat.search(name):
                antigen = antigen_name
                break

    is_autologous: bool | None = None
    if any(p.search(name) for p in AUTOLOGOUS_PATTERNS):
        is_autologous = True
    elif any(p.search(name) for p in ALLOGENEIC_PATTERNS):
        is_autologous = False

    return modality, antigen, is_autologous


def main():
    conn = psycopg.connect(DATABASE_URL)
    cur = conn.cursor()

    cur.execute("TRUNCATE cgt_annotations")
    conn.commit()

    cur.execute("""
        SELECT DISTINCT nct_id, name
        FROM interventions
        WHERE type IN ('DRUG','BIOLOGICAL','GENETIC','COMBINATION_PRODUCT')
          AND (is_noise = FALSE OR is_noise IS NULL)
          AND length(name) BETWEEN 3 AND 200
    """)
    rows = cur.fetchall()
    log.info("Scanning %d distinct (nct_id, intervention) rows", len(rows))

    from collections import Counter
    modality_counts: Counter[str] = Counter()
    annotated = 0
    inserts: list[tuple] = []

    for nct_id, name in rows:
        modality, antigen, is_auto = classify(name)
        if not modality:
            continue
        inserts.append((nct_id, name, modality, antigen, is_auto))
        modality_counts[modality] += 1
        annotated += 1
        if len(inserts) >= 5000:
            cur.executemany("""
                INSERT INTO cgt_annotations (nct_id, intervention_name, modality, target_antigen, is_autologous)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (nct_id, intervention_name) DO NOTHING
            """, inserts)
            conn.commit()
            inserts = []

    if inserts:
        cur.executemany("""
            INSERT INTO cgt_annotations (nct_id, intervention_name, modality, target_antigen, is_autologous)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (nct_id, intervention_name) DO NOTHING
        """, inserts)
        conn.commit()

    log.info("Annotated %d interventions", annotated)
    for mod, cnt in modality_counts.most_common():
        log.info("  %-16s %6d interventions", mod, cnt)

    # Distinct trials per modality
    cur.execute("""
        SELECT modality, count(DISTINCT nct_id) FROM cgt_annotations GROUP BY modality ORDER BY 2 DESC
    """)
    log.info("Distinct trials per modality:")
    for mod, cnt in cur.fetchall():
        log.info("  %-16s %6d trials", mod, cnt)

    # Materialized view
    cur.execute("DROP MATERIALIZED VIEW IF EXISTS mv_cgt")
    conn.commit()
    cur.execute("""
        CREATE MATERIALIZED VIEW mv_cgt AS
        SELECT
            modality,
            target_antigen,
            count(DISTINCT ca.nct_id) AS trial_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase = 'PHASE3') AS phase3_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.status = 'RECRUITING') AS recruiting_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase IN ('EARLY_PHASE1','PHASE1')) AS phase1_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3')) AS phase2_count
        FROM cgt_annotations ca
        JOIN trials t ON t.nct_id = ca.nct_id
        GROUP BY modality, target_antigen
    """)
    cur.execute("CREATE UNIQUE INDEX idx_mv_cgt ON mv_cgt(modality, coalesce(target_antigen,''))")
    conn.commit()
    log.info("mv_cgt created and populated")

    cur.execute("SELECT count(*) FROM cgt_annotations")
    log.info("cgt_annotations total: %d", cur.fetchone()[0])

    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
