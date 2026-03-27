"""Common medical term to MeSH term mapping."""

# Mapping of common clinical terms to their MeSH descriptors.
# This is a curated subset; a production system would use the UMLS API.
MESH_TERM_MAP: dict[str, str] = {
    # Conditions
    "diabetes": "Diabetes Mellitus",
    "type 1 diabetes": "Diabetes Mellitus, Type 1",
    "type 2 diabetes": "Diabetes Mellitus, Type 2",
    "breast cancer": "Breast Neoplasms",
    "lung cancer": "Lung Neoplasms",
    "colon cancer": "Colonic Neoplasms",
    "prostate cancer": "Prostatic Neoplasms",
    "heart failure": "Heart Failure",
    "hypertension": "Hypertension",
    "high blood pressure": "Hypertension",
    "depression": "Depressive Disorder",
    "anxiety": "Anxiety Disorders",
    "alzheimer": "Alzheimer Disease",
    "alzheimers": "Alzheimer Disease",
    "parkinson": "Parkinson Disease",
    "parkinsons": "Parkinson Disease",
    "asthma": "Asthma",
    "copd": "Pulmonary Disease, Chronic Obstructive",
    "rheumatoid arthritis": "Arthritis, Rheumatoid",
    "osteoarthritis": "Osteoarthritis",
    "multiple sclerosis": "Multiple Sclerosis",
    "epilepsy": "Epilepsy",
    "stroke": "Stroke",
    "obesity": "Obesity",
    "leukemia": "Leukemia",
    "lymphoma": "Lymphoma",
    "melanoma": "Melanoma",
    "hepatitis": "Hepatitis",
    "hepatitis b": "Hepatitis B",
    "hepatitis c": "Hepatitis C",
    "hiv": "HIV Infections",
    "aids": "Acquired Immunodeficiency Syndrome",
    "covid": "COVID-19",
    "covid-19": "COVID-19",
    "migraine": "Migraine Disorders",
    "chronic pain": "Chronic Pain",
    "fibromyalgia": "Fibromyalgia",
    "crohns disease": "Crohn Disease",
    "ulcerative colitis": "Colitis, Ulcerative",
    "psoriasis": "Psoriasis",
    "eczema": "Eczema",
    "anemia": "Anemia",
    "kidney disease": "Kidney Diseases",
    "liver disease": "Liver Diseases",
    "sepsis": "Sepsis",
    "pneumonia": "Pneumonia",
    # Interventions
    "metformin": "Metformin",
    "insulin": "Insulin",
    "ibuprofen": "Ibuprofen",
    "aspirin": "Aspirin",
    "chemotherapy": "Drug Therapy",
    "immunotherapy": "Immunotherapy",
    "radiation therapy": "Radiotherapy",
    "surgery": "Surgical Procedures, Operative",
    "physical therapy": "Physical Therapy Modalities",
    "cbt": "Cognitive Behavioral Therapy",
    "cognitive behavioral therapy": "Cognitive Behavioral Therapy",
}


def map_to_mesh(terms: list[str]) -> list[str]:
    """Map a list of common medical terms to MeSH descriptors.

    Returns the MeSH term if a mapping exists, otherwise returns the original term.
    """
    result = []
    for term in terms:
        normalized = term.lower().strip()
        mesh_term = MESH_TERM_MAP.get(normalized, term)
        if mesh_term not in result:
            result.append(mesh_term)
    return result
