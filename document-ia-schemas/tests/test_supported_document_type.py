import pytest

from document_ia_schemas import SupportedDocumentType


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("autre", SupportedDocumentType.AUTRE),
        ("quittance_loyer", SupportedDocumentType.QUITTANCE_LOYER),
        (
            "attestation_france_travail",
            SupportedDocumentType.ATTESTATION_FRANCE_TRAVAIL,
        ),
        ("attestation_hebergement", SupportedDocumentType.ATTESTATION_HEBERGEMENT),
        ("attestation_pension", SupportedDocumentType.ATTESTATION_PENSION),
        ("taxe_fonciere", SupportedDocumentType.TAXE_FONCIERE),
        ("attestation_caf_msa", SupportedDocumentType.ATTESTATION_CAF_MSA),
        (
            "attestation_demande_logement_social",
            SupportedDocumentType.ATTESTATION_DEMANDE_LOGEMENT_SOCIAL,
        ),
        ("dsac_agrement_ato", SupportedDocumentType.DSAC_AGREMENT_ATO),
        ("dsac_agrement_fstd", SupportedDocumentType.DSAC_AGREMENT_FSTD),
        ("dsac_agrement_lpo", SupportedDocumentType.DSAC_AGREMENT_LPO),
        ("dsac_certificat_med", SupportedDocumentType.DSAC_CERTIFICAT_MED),
        (
            "dsac_certificat_theorique_fcl",
            SupportedDocumentType.DSAC_CERTIFICAT_THEORIQUE_FCL,
        ),
        (
            "dsac_attestation_formation_fcl",
            SupportedDocumentType.DSAC_ATTESTATION_FORMATION_FCL,
        ),
        (
            "dsac_compte_rendu_epreuve_pratique_fcl",
            SupportedDocumentType.DSAC_COMPTE_RENDU_EPREUVE_PRATIQUE_FCL,
        ),
        ("dsac_carnet_de_vol", SupportedDocumentType.DSAC_CARNET_DE_VOL),
        ("dsac_licence_navigant_fcl", SupportedDocumentType.DSAC_LICENCE_NAVIGANT_FCL),
    ],
)
def test_supported_document_type_from_str_accepts_known_values(raw_value, expected):
    assert SupportedDocumentType.from_str(raw_value) == expected
