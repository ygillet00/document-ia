import typing
from datetime import date
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from document_ia_schemas import (
    INVALID_DATE_CODE,
    InvalidProperty,
    SupportedDocumentType,
    resolve_extract_schema,
)
from document_ia_schemas.dsac_carnet_de_vol import (
    CarnetDeVolModel,
    SeanceSimulateurModel,
    TypeExploitation,
    VolModel,
)
from document_ia_schemas.dsac_certificat_med import (
    CertificatMedicalModel,
    ClasseMedicale,
)
from document_ia_schemas.dsac_certificat_theorique_fcl import (
    CertificatTheoriqueFCLModel,
    EpreuveTheoriqueModel,
    LicenceVisee,
)
from document_ia_schemas.dsac_compte_rendu_epreuve_pratique_fcl import (
    CompteRenduEpreuvePratiqueFCLModel,
    ResultatEpreuve,
    TitreEvalueModel,
    TypeActe,
)
from document_ia_schemas.dsac_licence_navigant_fcl import (
    LicencePilotePartFCLModel,
    QualificationModel,
)

DSAC_TYPES = [
    "dsac_agrement_ato",
    "dsac_agrement_fstd",
    "dsac_agrement_lpo",
    "dsac_attestation_formation_fcl",
    "dsac_carnet_de_vol",
    "dsac_certificat_med",
    "dsac_certificat_theorique_fcl",
    "dsac_compte_rendu_epreuve_pratique_fcl",
    "dsac_licence_navigant_fcl",
]

# Schémas dont le modèle contient des sous-modèles (tableaux du document).
DSAC_TYPES_WITH_NESTED_MODELS = [
    "dsac_agrement_ato",
    "dsac_agrement_fstd",
    "dsac_carnet_de_vol",
    "dsac_certificat_theorique_fcl",
    "dsac_compte_rendu_epreuve_pratique_fcl",
    "dsac_licence_navigant_fcl",
]

INVALID_DATE = InvalidProperty(code=INVALID_DATE_CODE, raw_value="2026-02-29")


def _contains_key_recursively(payload: Any, target_key: str) -> bool:
    if isinstance(payload, dict):
        if target_key in payload:
            return True
        return any(
            _contains_key_recursively(value, target_key) for value in payload.values()
        )
    if isinstance(payload, list):
        return any(_contains_key_recursively(item, target_key) for item in payload)
    return False


def _document_models(model: type[BaseModel]) -> list[type[BaseModel]]:
    """Renvoie le modèle et ses sous-modèles, hors `InvalidProperty`."""
    found: list[type[BaseModel]] = [model]

    def visit(annotation: Any) -> None:
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            if annotation is not InvalidProperty and annotation not in found:
                found.extend(_document_models(annotation))
            return
        for argument in typing.get_args(annotation):
            visit(argument)

    for field in model.model_fields.values():
        visit(field.annotation)
    return list(dict.fromkeys(found))


@pytest.mark.parametrize("type_name", DSAC_TYPES)
def test_resolve_dsac_schema(type_name):
    schema = resolve_extract_schema(type_name)

    assert type(schema).__name__.endswith("ExtractSchema")
    assert schema.type == type_name
    assert schema.name
    assert schema.description
    assert SupportedDocumentType.from_str(type_name).value == type_name

    json_schema = schema.get_json_schema_dict()
    assert json_schema["properties"]
    assert not _contains_key_recursively(json_schema, "metrics")


@pytest.mark.parametrize("type_name", DSAC_TYPES_WITH_NESTED_MODELS)
def test_dsac_nested_models_are_exported_without_metrics(type_name):
    schema = resolve_extract_schema(type_name)
    nested_models = _document_models(schema.document_model)[1:]

    json_schema = schema.get_json_schema_dict()

    assert nested_models
    for nested_model in nested_models:
        definition = json_schema["$defs"][nested_model.__name__]
        assert definition["properties"]
        assert not _contains_key_recursively(definition, "metrics")


@pytest.mark.parametrize("type_name", DSAC_TYPES)
def test_dsac_examples_are_valid(type_name):
    schema = resolve_extract_schema(type_name)
    model = schema.document_model

    assert len(schema.examples) >= 2

    for example in schema.examples:
        assert isinstance(example, model)
        assert model.model_validate(example.model_dump()) == example
        assert model.model_validate_json(example.model_dump_json()) == example
        assert not _contains_key_recursively(example.model_dump(), "raw_value")


@pytest.mark.parametrize("type_name", DSAC_TYPES)
def test_dsac_fields_have_no_inline_examples(type_name):
    schema = resolve_extract_schema(type_name)

    for model in _document_models(schema.document_model):
        for name, field in model.model_fields.items():
            assert field.description, f"{model.__name__}.{name}"
            assert not field.examples, f"{model.__name__}.{name}"


def test_dsac_carnet_de_vol_nested_fuzzy_date():
    model = CarnetDeVolModel(
        vols=[
            VolModel(date_vol="08/10/2026", type_exploitation="SE"),
            VolModel(date_vol="2026-02-29"),
        ],
        seances_simulateur=[SeanceSimulateurModel(date_seance="2026-02-29")],
    )

    assert model.vols[0].date_vol == date(2026, 10, 8)
    assert model.vols[0].type_exploitation == TypeExploitation.SE
    assert model.vols[1].date_vol == INVALID_DATE
    assert model.seances_simulateur[0].date_seance == INVALID_DATE


def test_dsac_certificat_theorique_nested_fuzzy_date():
    model = CertificatTheoriqueFCLModel(
        licences_visees=["LAPL", "PPL"],
        date_reussite="04.03.2026",
        epreuves=[
            EpreuveTheoriqueModel(matiere="Air Law", date_epreuve="2026-02-29"),
        ],
    )

    assert model.licences_visees == [LicenceVisee.LAPL, LicenceVisee.PPL]
    assert model.date_reussite == date(2026, 3, 4)
    assert model.epreuves[0].date_epreuve == INVALID_DATE


def test_dsac_licence_navigant_fcl_nested_fuzzy_date():
    model = LicencePilotePartFCLModel(
        qualifications=[
            QualificationModel(
                libelle="SEP terrestre",
                date_epreuve="20/05/2025",
                valide_jusqu_au="2026-02-29",
            )
        ],
    )

    assert model.qualifications[0].date_epreuve == date(2025, 5, 20)
    assert model.qualifications[0].valide_jusqu_au == INVALID_DATE


def test_dsac_closed_value_fields_are_enums():
    certificat = CertificatMedicalModel(classe="classe_2")
    compte_rendu = CompteRenduEpreuvePratiqueFCLModel(
        titres_evalues=[
            TitreEvalueModel(titre="IR", acte="prorogation", resultat="reussite"),
        ],
    )

    assert certificat.classe == ClasseMedicale.CLASSE_2
    assert compte_rendu.titres_evalues[0].acte == TypeActe.PROROGATION
    assert compte_rendu.titres_evalues[0].resultat == ResultatEpreuve.REUSSITE

    with pytest.raises(ValidationError):
        CertificatMedicalModel(classe="Classe 3")
