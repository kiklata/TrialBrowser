"""
Classify interventions into CGT modalities with two-level hierarchy:
  category  → Cell Therapy | Gene Therapy | RNA Therapy | Oncolytic Virus
  cell_type → T Cell | NK Cell | Stem Cell | Myeloid/DC | Treg | Islet | CIK | (None for non-cell)
  modality  → CAR-T | TCR-T | TIL | CAR-NK | NK | HSC | MSC | iPSC | DC Vaccine |
              CAR-Mac | Treg | Islet | CIK | AAV | Lentiviral | CRISPR |
              siRNA | ASO | mRNA | Oncolytic Virus

Also covers ASO/siRNA/mRNA drugs already in the drugs table (not just intervention names).
"""
from __future__ import annotations
import logging, re, psycopg
from collections import Counter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("classify_cgt")

DATABASE_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"

# ── Cell type lookup (deterministic from modality) ───────────────────────────
MODALITY_TO_META: dict[str, tuple[str, str]] = {
    # modality → (category, cell_type)
    'CAR-T':          ('Cell Therapy',    'T Cell'),
    'TCR-T':          ('Cell Therapy',    'T Cell'),
    'TIL':            ('Cell Therapy',    'T Cell'),
    'γδ T':           ('Cell Therapy',    'T Cell'),
    'CAR-NK':         ('Cell Therapy',    'NK Cell'),
    'NK':             ('Cell Therapy',    'NK Cell'),
    'HSC':            ('Cell Therapy',    'Stem Cell'),
    'MSC':            ('Cell Therapy',    'Stem Cell'),
    'iPSC':           ('Cell Therapy',    'Stem Cell'),
    'DC Vaccine':     ('Cell Therapy',    'Myeloid / DC'),
    'CAR-Mac':        ('Cell Therapy',    'Myeloid / DC'),
    'Treg':           ('Cell Therapy',    'Treg'),
    'Islet':          ('Cell Therapy',    'Islet / Beta Cell'),
    'CIK':            ('Cell Therapy',    'CIK'),
    # Gene therapy: by mechanism (not delivery vector)
    'Gene Addition':  ('Gene Therapy',    None),   # AAV non-integrating / episomal
    'Gene Integration':('Gene Therapy',  None),   # Lentiviral/retroviral stable integration
    'DSB Editing':    ('Gene Therapy',    None),   # CRISPR/Cas9, ZFN, TALEN (double-strand break)
    'Base Editing':   ('Gene Therapy',    None),   # CBE/ABE, no DSB
    'Prime Editing':  ('Gene Therapy',    None),   # pegRNA + reverse transcriptase
    'Epigenetic Editing':('Gene Therapy', None),   # dCas9-DNMT3A, CRISPRoff etc.
    'siRNA':          ('RNA Therapy',     None),
    'ASO':            ('RNA Therapy',     None),
    'mRNA':           ('RNA Therapy',     None),
    'Oncolytic Virus':('Oncolytic Virus', None),
}

# ── Modality patterns (order = priority, specific first) ────────────────────
MODALITY_PATTERNS: list[tuple[str, list[str]]] = [
    # ── Cell Therapy: T Cell ────────────────────────────────────────────────
    ('CAR-T', [
        r'chimeric antigen receptor.*t.?cell',
        r't.?cell.*chimeric antigen receptor',
        r'\bcar[-\s]?t\b',
        r'\bcart[-\s]?\d',
        r'\banti[-\s]?\w+[-\s]car[-\s]?t',
        r'car19\b', r'cart19\b',
        r'\bcd\d+[-\s]?car[-\s]?t',
        r'\bcar[-\s]?modified.*t.?cell',
        r'thisCART', r'MB-CART', r'IM19 CAR',
        r'\baxi[-\s]?cel\b', r'axicabtagene',
        r'tisagenlecleucel', r'lisocabtagene',
        r'ciltacabtagene', r'idecabtagene', r'brexucabtagene',
        r'obecabtagene', r'obe-cel',
        # Named CAR-T development codes seen in interventions
        r'\bbb2121\b', r'\bbb21217\b',            # ide-cel (Abecma)
        r'\bjnj-68284528\b', r'\bcarvykti\b',     # cilta-cel
        r'\bkyv-\d+\b',                           # Kyverna CAR-Ts
        r'\bcnct19\b', r'\bbz019\b',              # CD19 CAR-Ts
        r'\bcc-97540\b', r'\bcc-98633\b',         # BMS/Calgene CAR-Ts
        r'\bcaba-201\b', r'\bdsg3-caart\b',       # Cabaletta CAART
        r'\blb1901\b', r'\blb1908\b', r'\blb2102\b',  # Legend Biotech CAR-Ts
        r'\bcyad-\d+\b',                          # Celyad CAR-Ts
        r'\bct048\b', r'\bct041\b',               # Carsgen/CT048 CLDN18.2
        r'\bori-c\d+\b',                          # Oric CAR-Ts
        r'\btmpsma-02\b',
        r'\bmc-arh\d+\b',                         # MCARH109-style
        r'\bgycar\b', r'\btagar\b', r'\bagar\b.*t.?cell',
    ]),
    ('TCR-T', [
        r'\btcr[-\s]?t\b',
        r'tcr[-\s]?modified.*t.?cell',
        r't.?cell.*receptor.*engineer',
        r'engineered.*tcr',
        r'neoantigen.*tcr',
        r'afami-cel', r'afamitresgene', r'tebentafusp',
        r'transgenic.*tcr',
    ]),
    ('TIL', [
        r'\btil\b',
        r'tumor.?infiltrat',
        r'tumour.?infiltrat',
        r'lifileucel', r'amtagvi',
        r'tumor.?reactive.*t.?cell',
        r'lymphodepleted.*t.?cell',
    ]),
    ('γδ T', [
        r'gamma.?delta.*t.?cell',
        r'gammadelta.*t',
        r'\bvgamma\b', r'\bvdelta\b',
        r'γδ.*t.?cell',
    ]),
    # ── Cell Therapy: NK ────────────────────────────────────────────────────
    ('CAR-NK', [
        r'car[-\s]?nk',
        r'chimeric antigen receptor.*nk',
        r'nk.*chimeric antigen receptor',
        r'car.*natural killer',
        r'FT596', r'FT576',
        r'\bnkx0\d+\b',                           # Nkarta NKX019 etc.
        r'\bsynkir[-\s]?\d+\b',                   # SynKIR-110, -310
    ]),
    ('NK', [
        r'\bnk cell',
        r'natural killer cell',
        r'\bnk[-\s]cell',
        r'nk92', r'nkarta', r'nkgen',
    ]),
    # ── Cell Therapy: Stem Cell ─────────────────────────────────────────────
    ('HSC', [
        r'cd34\+.*gene',
        r'gene.*cd34\+',
        r'cd34.*transduced',
        r'transduced.*cd34',
        r'hematopoietic stem.*gene',
        r'stem cell.*lentiviral',
        r'lentiviral.*stem cell',
        r'autologous.*transduced.*cd34',
        r'betibeglogene', r'lovotibeglogene',
        r'exagamglogene', r'omidubicel',
        r'gene.*corrected.*hspc',
        r'hspc.*gene',
    ]),
    ('iPSC', [
        r'\bipsc\b',
        r'induced pluripotent',
        r'ipsc.?derived',
        r'ipsc.?nk', r'ipsc.?t',
        r'FT516', r'FT538', r'FT819',
    ]),
    ('MSC', [
        r'mesenchymal stem cell',
        r'\bmsc\b',
        r'mesenchymal stromal cell',
        r'umbilical cord.*stem',
        r'bone marrow.*mesenchymal',
        r'adipose.*mesenchymal',
        r'wharton.?s jelly',
    ]),
    # ── Cell Therapy: Myeloid / DC ──────────────────────────────────────────
    ('CAR-Mac', [
        r'car[-\s]?mac\b',
        r'car[-\s]?mono\b',
        r'car.*macrophage',
        r'car[-\s]?monocyte',
        r'ct-0508', r'ct-0525',
    ]),
    ('DC Vaccine', [
        r'dendritic cell',
        r'\bdc vaccine\b', r'\bdc-vaccine\b',
        r'dc.*vaccine', r'vaccine.*dc\b',
        r'\bprovenge\b', r'sipuleucel',
        r'monocyte.*derived.*dc',
        r'neoantigen.*dc',
        r'tumor.*antigen.*dc',
        r'pulsed.*dc',
        r'dc.*pulsed',
        r'autologous.*dc',
        r'allogeneic.*dc',
        r'CIK.*DC', r'DC.*CIK',
        r'ctl.*dc', r'dc.*ctl',
    ]),
    # ── Cell Therapy: Treg ──────────────────────────────────────────────────
    ('Treg', [
        r'\btreg\b',
        r'regulatory t.?cell',
        r't.?regulatory',
        r'car.?treg\b',
        r'quell.*treg',
    ]),
    # ── Cell Therapy: Islet / Beta Cell ─────────────────────────────────────
    ('Islet', [
        r'islet.*transplant',
        r'pancreatic.*islet',
        r'islet.*cell',
        r'beta.?cell.*transplant',
        r'allogeneic.*islet',
        r'encapsulated.*islet',
    ]),
    # ── Cell Therapy: CIK ───────────────────────────────────────────────────
    ('CIK', [
        r'\bcik\b(?!.*dc)',
        r'cytokine.?induced killer',
    ]),
    # ── Oncolytic Virus (before gene therapy to avoid AAV overlap) ───────────
    ('Oncolytic Virus', [
        r'oncolytic',
        r'talimogene', r'\bt-vec\b', r'\btvec\b',
        r'\bh101\b', r'cg0070', r'cavatak',
        r'pelareorep', r'pexastimogene',
        r'oladenovec', r'teserpaturev', r'nadofaragene',
        r'enadenotucirev', r'RP1\b', r'RP2\b', r'RP3\b',
    ]),
    # ── Gene Therapy: Base Editing (DSB-free, most specific first) ───────────
    ('Base Editing', [
        r'base edit',
        r'adenine base editor', r'cytosine base editor',
        r'\bABE\d', r'\bCBE\d',                # ABE7, CBE4 etc.
        r'BEAM-101', r'BEAM-103', r'BEAM-201',
        r'BEAM-301', r'BEAM-302', r'BEAM-F3(?!\s)',
        r'VERVE-101', r'VERVE-102',
        r'EDIT-301', r'EDIT-401',
        r'hematopoietic.*base edit',
        r'in vivo base edit',
    ]),
    # ── Gene Therapy: Prime Editing ──────────────────────────────────────────
    ('Prime Editing', [
        r'prime edit',
        r'\bpegRNA\b',
        r'PM359\b', r'PM577',
        r'PRIME-\d',
        r'nCas9.*reverse transcriptase',
    ]),
    # ── Gene Therapy: Epigenetic Editing ─────────────────────────────────────
    ('Epigenetic Editing', [
        r'epigenetic edit',
        r'CRISPRoff', r'CRISPRon',
        r'dCas9.*DNMT', r'dCas9.*TET',
        r'DNA methylat.*edit',
        r'histone.*edit',
        r'TUNE-401',
        r'EPI-321',
    ]),
    # ── Gene Therapy: DSB-based gene editing (CRISPR/ZFN/TALEN) ─────────────
    ('DSB Editing', [
        r'\bcrispr\b', r'\bcas9\b', r'\bcas12\b',
        r'crispr.?cas',
        r'\bzfn\b', r'zinc finger nuclease',
        r'\btalen\b',
        r'exagamglogene', r'casgevy',
        r'exa-cel',
        r'NTLA-2001', r'NTLA-2002', r'NTLA-3001', r'NTLA-5001',
        r'EDIT-101',
        r'GRAPHITE',
        r'in vivo.*crispr',
        r'crispr.*in vivo',
    ]),
    # ── Gene Therapy: Gene Integration (Lentiviral/Retroviral) ───────────────
    ('Gene Integration', [
        r'lentiviral vector',
        r'lentivirus.*vector',
        r'\blv[-\s]?\d(?!5FU)',   # exclude LV5FU2 (chemotherapy)
        r'lenti.*transduced',
        r'retroviral vector',
        r'gammaretroviral',
        r'betibeglogene', r'lovotibeglogene',   # LV-based gene therapies
    ]),
    # ── Gene Therapy: Gene Addition (AAV / non-integrating) ──────────────────
    ('Gene Addition', [
        r'\baav\d*[-\s.]',
        r'\baav\b(?!.*car)',
        r'\brh\d+[-\s]?aav',
        r'adeno.?associated virus',
        r'scaav', r'raav\b',
        r'voretigene', r'onasemnogene',
        r'valoctocogene', r'etranacogene',
        r'fidanacogene', r'benapodocogene',
        r'delandistrogene', r'roctavian',
        r'hemgenix', r'elevidys',
        r'fordadistrogene', r'SRP-9001',
    ]),
    # ── RNA Therapy: siRNA ───────────────────────────────────────────────────
    ('siRNA', [
        r'\bsirna\b', r'small interfering rna', r'\brnai\b',
        r'\binclisiran\b', r'\bleqvio\b',
        r'\bpatisiran\b', r'\bonpattro\b',
        r'\bgivosiran\b', r'\bgivlaari\b',
        r'\blumasiran\b', r'\boxlumo\b',
        r'\bvutrisiran\b', r'\bamvuttra\b',
        r'\bfitusiran\b',
        r'\bnedosiran\b', r'\bbyooviz\b',
        r'\bcemdisiran\b',
        r'\bcosdosiran\b',
        r'\bzodasiren\b',
    ]),
    # ── RNA Therapy: ASO ─────────────────────────────────────────────────────
    ('ASO', [
        r'antisense oligonucleotide',
        r'\baso\b(?!\w)',
        r'\bnusinersen\b', r'\bspinraza\b',
        r'\beteplirsen\b', r'\bexondys\b',
        r'\bgolodirsen\b', r'\bvyondys\b',
        r'\bviltolarsen\b', r'\bviltepso\b',
        r'\bcasimersen\b', r'\bamondys\b',
        r'\binotersen\b', r'\btegsedi\b',
        r'\beplontersen\b', r'\bwainua\b',
        r'\bmipomersen\b', r'\bkynamro\b',
        r'\bvolanesorsen\b', r'\bwaylivra\b',
        r'\btofersen\b', r'\bqalsody\b',
        r'\bimetelstat\b', r'\bryzykind\b',
        r'\bfomivirsen\b',
        r'\bgapmer\b',
    ]),
    # ── RNA Therapy: mRNA ────────────────────────────────────────────────────
    ('mRNA', [
        # Named mRNA products
        r'\bbnt162\b', r'\bbnt111\b', r'\bbnt113\b', r'\bbnt116\b',
        r'\bmrna-12\d\d\b', r'\bmrna-10\d\d\b', r'\bmrna-\d{4}\b',
        r'\bcomirnaty\b', r'\bspikevax\b',
        # Generic patterns
        r'\bmrna vaccine\b', r'\bmrna.?based vaccine\b',
        r'self.?amplifying.*mrna', r'\bsarna\b', r'\bsamrna\b',
        r'mrna.*therap', r'mrna.*replac', r'mrna.*encod',
        r'lipid.*nanoparticle.*mrna', r'lnp.*mrna',
        r'\bmrna.*cancer', r'cancer.*\bmrna\b',
        r'neoantigen.*mrna', r'mrna.*neoantigen',
        r'circular.*mrna', r'self.?replicat.*rna',
        r'mrt5005',
    ]),
]

# ── Drug-name → modality map (for drugs-table lookup pass) ──────────────────
DRUG_NAME_TO_MODALITY: dict[str, str] = {
    # siRNA
    'inclisiran': 'siRNA', 'leqvio': 'siRNA',
    'patisiran': 'siRNA', 'onpattro': 'siRNA',
    'givosiran': 'siRNA', 'givlaari': 'siRNA',
    'lumasiran': 'siRNA', 'oxlumo': 'siRNA',
    'vutrisiran': 'siRNA', 'amvuttra': 'siRNA',
    'fitusiran': 'siRNA',
    'nedosiran': 'siRNA',
    'cemdisiran': 'siRNA',
    'cosdosiran': 'siRNA',
    # ASO
    'nusinersen': 'ASO', 'spinraza': 'ASO',
    'eteplirsen': 'ASO', 'exondys 51': 'ASO',
    'golodirsen': 'ASO', 'vyondys 45': 'ASO',
    'viltolarsen': 'ASO', 'viltepso': 'ASO',
    'casimersen': 'ASO', 'amondys 45': 'ASO',
    'inotersen': 'ASO', 'tegsedi': 'ASO',
    'eplontersen': 'ASO', 'wainua': 'ASO',
    'mipomersen': 'ASO', 'kynamro': 'ASO',
    'volanesorsen': 'ASO', 'waylivra': 'ASO',
    'tofersen': 'ASO', 'qalsody': 'ASO',
    'imetelstat': 'ASO', 'ryzykind': 'ASO',
    'fomivirsen': 'ASO',
    # mRNA
    'bnt162b2': 'mRNA', 'comirnaty': 'mRNA',
    'mrna-1273': 'mRNA', 'spikevax': 'mRNA',
    'mrna-1345': 'mRNA', 'mrna-1010': 'mRNA',
    'mrna-1647': 'mRNA', 'mrna-1283': 'mRNA',
    'mrna-1083': 'mRNA', 'mrna-4157': 'mRNA',
    'mrna-4359': 'mRNA',
}

# ── Target antigen extraction ────────────────────────────────────────────────
TARGET_ANTIGEN_PATTERNS: list[tuple[str, str]] = [
    (r'\bbcma\b', 'BCMA'), (r'\btnfrsf17\b', 'BCMA'),
    (r'\bcd19\b', 'CD19'), (r'\bcd22\b', 'CD22'),
    (r'\bcd7\b', 'CD7'), (r'\bcd30\b', 'CD30'),
    (r'\bcd33\b', 'CD33'), (r'\bcd38\b', 'CD38'),
    (r'\bcd70\b', 'CD70'), (r'\bcd123\b', 'CD123'),
    (r'\bcd138\b', 'CD138'), (r'\bcd5\b', 'CD5'),
    (r'\bcd4\b(?!\d)', 'CD4'), (r'\bgprc5d\b', 'GPRC5D'),
    (r'\bfcrl5\b', 'FCRL5'), (r'\bgd2\b', 'GD2'),
    (r'\bher2\b', 'HER2'), (r'\begfr\b', 'EGFR'),
    (r'\bmsln\b|mesothelin', 'MSLN'), (r'\bepcam\b', 'EPCAM'),
    (r'\bmuc1\b', 'MUC1'), (r'\bmuc16\b', 'MUC16'),
    (r'\bgpc3\b', 'GPC3'), (r'\bcea\b', 'CEA'),
    (r'\bpsma\b', 'PSMA'), (r'\bflt3\b', 'FLT3'),
    (r'\bslamf7\b|cs1\b', 'SLAMF7'), (r'\bpd[-\s]?l1\b', 'PDL1'),
    (r'\btrop[-\s]?2\b', 'TROP2'), (r'\bcd20\b', 'CD20'),
    (r'\bcd10\b', 'CD10'), (r'\bcd44\b', 'CD44'),
    (r'\bfolr1\b|folate receptor', 'FOLR1'),
    (r'\bror1\b', 'ROR1'), (r'\bnkg2d\b', 'NKG2D'),
]

CELL_MODALITIES = {
    'CAR-T', 'TCR-T', 'TIL', 'γδ T', 'CAR-NK', 'NK',
    'DC Vaccine', 'CAR-Mac',
}

AUTOLOGOUS_RE = re.compile(r'autolog|自体', re.IGNORECASE)
ALLOGENEIC_RE = re.compile(r'allogene|allogenic|universal|off.the.shelf|ipsc|\bucar|allograft', re.IGNORECASE)

# Titles that mention CGT only as context (prior/concurrent therapy), not as the study drug.
# Used in Pass 3 to avoid false-positive title-based classification.
_FOLLOWUP_TITLE_RE = re.compile(
    r'\b(after|post[\s-]|following|relapsed after|progression after|salvage after|'
    r'prevention of|management of|treatment of .{0,40}(toxicit|syndrome|complication)|'
    r'imaging|predict\w*|detect\w*|monitoring|biomarker)\b'
    r'.{0,60}'
    r'\b(car[-\s]?t|car[-\s]?nk|chimeric antigen receptor|cell therap|cgt)\b'
    r'|'
    r'\b(car[-\s]?t|car[-\s]?nk|chimeric antigen receptor|cell therap)\b'
    r'.{0,40}'
    r'\b(associated|induced|related|toxicit|syndrome|complication)\b',
    re.IGNORECASE,
)

COMPILED_MODALITIES = [
    (mod, [re.compile(p, re.IGNORECASE) for p in pats])
    for mod, pats in MODALITY_PATTERNS
]
COMPILED_ANTIGENS = [(re.compile(p, re.IGNORECASE), ag) for p, ag in TARGET_ANTIGEN_PATTERNS]


def classify(name: str) -> tuple[str | None, str | None, bool | None]:
    """Return (modality, antigen, is_autologous)."""
    modality = None
    for mod, pats in COMPILED_MODALITIES:
        if any(p.search(name) for p in pats):
            modality = mod
            break
    if not modality:
        return None, None, None

    antigen = None
    if modality in CELL_MODALITIES:
        for pat, ag in COMPILED_ANTIGENS:
            if pat.search(name):
                antigen = ag
                break

    is_auto: bool | None = None
    if AUTOLOGOUS_RE.search(name):
        is_auto = True
    elif ALLOGENEIC_RE.search(name):
        is_auto = False

    return modality, antigen, is_auto


def main():
    conn = psycopg.connect(DATABASE_URL)
    cur = conn.cursor()

    cur.execute("TRUNCATE cgt_annotations")
    conn.commit()

    # ── Pass 1: scan interventions table ────────────────────────────────────
    cur.execute("""
        SELECT DISTINCT nct_id, name
        FROM interventions
        WHERE type IN ('DRUG','BIOLOGICAL','GENETIC','COMBINATION_PRODUCT')
          AND (is_noise = FALSE OR is_noise IS NULL)
          AND length(name) BETWEEN 3 AND 200
    """)
    rows = cur.fetchall()
    log.info("Pass 1: scanning %d (nct_id, intervention) rows", len(rows))

    modality_counts: Counter[str] = Counter()
    inserts: list[tuple] = []

    for nct_id, name in rows:
        modality, antigen, is_auto = classify(name)
        if not modality:
            continue
        category, cell_type = MODALITY_TO_META.get(modality, (None, None))
        inserts.append((nct_id, name, modality, antigen, is_auto, category, cell_type))
        modality_counts[modality] += 1
        if len(inserts) >= 5000:
            cur.executemany("""
                INSERT INTO cgt_annotations
                  (nct_id, intervention_name, modality, target_antigen, is_autologous, category, cell_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (nct_id, intervention_name) DO UPDATE
                  SET modality=EXCLUDED.modality, category=EXCLUDED.category,
                      cell_type=EXCLUDED.cell_type
            """, inserts)
            conn.commit()
            inserts = []

    if inserts:
        cur.executemany("""
            INSERT INTO cgt_annotations
              (nct_id, intervention_name, modality, target_antigen, is_autologous, category, cell_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (nct_id, intervention_name) DO UPDATE
              SET modality=EXCLUDED.modality, category=EXCLUDED.category,
                  cell_type=EXCLUDED.cell_type
        """, inserts)
        conn.commit()
    log.info("Pass 1: annotated %d interventions", sum(modality_counts.values()))

    # ── Pass 2: pick up ASO/siRNA/mRNA via canonical drug names ─────────────
    # These drugs are in the drugs table with INN names; their intervention
    # name in the trial may differ (e.g. "Spinraza" vs "nusinersen").
    drug_names_list = list(DRUG_NAME_TO_MODALITY.keys())
    cur.execute("""
        SELECT DISTINCT td.nct_id, d.name AS drug_name
        FROM drugs d
        JOIN trial_drugs td ON td.drug_id = d.id
        WHERE lower(d.name) = ANY(%s)
    """, (drug_names_list,))
    drug_rows = cur.fetchall()
    log.info("Pass 2: %d (nct_id, drug) rows via drugs table", len(drug_rows))

    p2_inserts: list[tuple] = []
    for nct_id, drug_name in drug_rows:
        modality = DRUG_NAME_TO_MODALITY.get(drug_name.lower())
        if not modality:
            continue
        category, cell_type = MODALITY_TO_META.get(modality, (None, None))
        p2_inserts.append((nct_id, drug_name, modality, None, None, category, cell_type))
        modality_counts[modality] += 1

    if p2_inserts:
        cur.executemany("""
            INSERT INTO cgt_annotations
              (nct_id, intervention_name, modality, target_antigen, is_autologous, category, cell_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (nct_id, intervention_name) DO NOTHING
        """, p2_inserts)
        conn.commit()
    log.info("Pass 2: added %d rows", len(p2_inserts))

    # ── Pass 3: title-based fallback for opaque-code interventions ─────────
    # Many CGT trials register their product under an internal code
    # (CT-0525, JNJ-68284528, BZ019, …) that matches no intervention-name
    # pattern. When the trial TITLE clearly names the modality, classify
    # from the title instead.
    # Safeguards against false positives (trials that only mention CGT as
    # context — e.g. "Nivolumab for relapse post CAR-T"):
    #   1. Trial must have ≥1 BIOLOGICAL/GENETIC/COMBINATION_PRODUCT intervention
    #   2. Title must not look like a follow-up/supportive-care study
    cur.execute("""
        SELECT t.nct_id, t.title,
               (SELECT iv.name FROM interventions iv
                 WHERE iv.nct_id = t.nct_id
                   AND iv.type IN ('BIOLOGICAL','GENETIC','COMBINATION_PRODUCT')
                   AND (iv.is_noise = FALSE OR iv.is_noise IS NULL)
                 ORDER BY (iv.type = 'GENETIC') DESC, length(iv.name) ASC
                 LIMIT 1) AS best_iv
        FROM trials t
        WHERE t.nct_id NOT IN (SELECT DISTINCT nct_id FROM cgt_annotations)
          AND t.title IS NOT NULL
          AND EXISTS (
                SELECT 1 FROM interventions iv
                WHERE iv.nct_id = t.nct_id
                  AND iv.type IN ('BIOLOGICAL','GENETIC','COMBINATION_PRODUCT')
                  AND (iv.is_noise = FALSE OR iv.is_noise IS NULL))
    """)
    title_rows = cur.fetchall()
    log.info("Pass 3: checking %d unclassified trials via title", len(title_rows))

    p3_inserts: list[tuple] = []
    for nct_id, title, best_iv in title_rows:
        if not title or not best_iv:
            continue
        # Skip follow-up / supportive-care studies
        if _FOLLOWUP_TITLE_RE.search(title):
            continue
        modality, antigen, is_auto = classify(title)
        if not modality:
            continue
        category, cell_type = MODALITY_TO_META.get(modality, (None, None))
        p3_inserts.append((nct_id, best_iv, modality, antigen, is_auto, category, cell_type))
        modality_counts[modality] += 1

    if p3_inserts:
        cur.executemany("""
            INSERT INTO cgt_annotations
              (nct_id, intervention_name, modality, target_antigen, is_autologous, category, cell_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (nct_id, intervention_name) DO UPDATE
              SET modality=EXCLUDED.modality, target_antigen=EXCLUDED.target_antigen,
                  is_autologous=EXCLUDED.is_autologous, category=EXCLUDED.category,
                  cell_type=EXCLUDED.cell_type
        """, p3_inserts)
        conn.commit()
    log.info("Pass 3: added %d rows via title classification", len(p3_inserts))

    # ── Stats ────────────────────────────────────────────────────────────────
    for mod, cnt in modality_counts.most_common():
        log.info("  %-18s %5d interventions", mod, cnt)

    cur.execute("""
        SELECT modality, cell_type, count(DISTINCT nct_id)
        FROM cgt_annotations GROUP BY modality, cell_type ORDER BY 3 DESC
    """)
    log.info("Distinct trials per modality:")
    for mod, ct, cnt in cur.fetchall():
        log.info("  %-18s [%-18s] %5d trials", mod, ct or '—', cnt)

    # ── Rebuild materialized view ────────────────────────────────────────────
    cur.execute("DROP MATERIALIZED VIEW IF EXISTS mv_cgt")
    conn.commit()
    cur.execute("""
        CREATE MATERIALIZED VIEW mv_cgt AS
        SELECT
            ca.category,
            ca.cell_type,
            ca.modality,
            ca.target_antigen,
            count(DISTINCT ca.nct_id)                                               AS trial_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase = 'PHASE3')             AS phase3_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.status = 'RECRUITING')        AS recruiting_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase IN ('EARLY_PHASE1','PHASE1'))      AS phase1_count,
            count(DISTINCT ca.nct_id) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3'))          AS phase2_count
        FROM cgt_annotations ca
        JOIN trials t ON t.nct_id = ca.nct_id
        GROUP BY ca.category, ca.cell_type, ca.modality, ca.target_antigen
    """)
    cur.execute("""
        CREATE UNIQUE INDEX idx_mv_cgt
        ON mv_cgt(modality, coalesce(target_antigen,''))
    """)
    conn.commit()

    cur.execute("SELECT count(*) FROM cgt_annotations")
    log.info("cgt_annotations total: %d", cur.fetchone()[0])
    log.info("mv_cgt rebuilt. DONE")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
