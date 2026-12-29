import typing
from datetime import date
from enum import Enum
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from document_ia_schemas import (
    INVALID_DATE_CODE,
    BaseDocumentTypeSchema,
    InvalidProperty,
    Metric,
    SupportedDocumentType,
    resolve_extract_schema,
)
from document_ia_schemas import dsac_agrement_fstd as fstd
from document_ia_schemas import dsac_attestation_formation_fcl as attestation
from document_ia_schemas import dsac_carnet_de_vol as carnet
from document_ia_schemas import dsac_certificat_med as medical
from document_ia_schemas import dsac_certificat_theorique_fcl as theorique
from document_ia_schemas import dsac_compte_rendu_epreuve_pratique_fcl as compte_rendu
from document_ia_schemas import dsac_licence_navigant_fcl as licence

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

# (modèle, champ, valeur brute renvoyée par le LLM, membre attendu)
ENUM_FIELDS = [
    (
        medical.CertificatMedicalModel,
        "classe",
        "classe_2",
        medical.ClasseMedicale.CLASSE_2,
    ),
    (fstd.AgrementFSTDModel, "type_fstd", "FNPT", fstd.TypeFSTD.FNPT),
    (
        fstd.AgrementFSTDModel,
        "categorie_aeronef",
        "H",
        fstd.CategorieAeronef.HELICOPTERE,
    ),
    (fstd.CaracteristiqueFCSModel, "code", "VIS", fstd.CodeCaracteristiqueFCS.VIS),
    (
        theorique.CertificatTheoriqueFCLModel,
        "categorie_aeronef",
        "As",
        theorique.CategorieAeronef.DIRIGEABLE,
    ),
    (
        theorique.CertificatTheoriqueFCLModel,
        "reglementation",
        "Part-SFCL",
        theorique.Reglementation.PART_SFCL,
    ),
    (
        attestation.AttestationFormationFCLModel,
        "type_acte",
        "extension_privileges",
        attestation.TypeActe.EXTENSION_PRIVILEGES,
    ),
    (
        attestation.AttestationFormationFCLModel,
        "categorie_aeronef",
        "S",
        attestation.CategorieAeronef.PLANEUR,
    ),
    (
        compte_rendu.TitreEvalueModel,
        "acte",
        "prorogation",
        compte_rendu.TypeActe.PROROGATION,
    ),
    (
        compte_rendu.TitreEvalueModel,
        "resultat",
        "reussite_partielle",
        compte_rendu.ResultatEpreuve.REUSSITE_PARTIELLE,
    ),
    (
        compte_rendu.CompteRenduEpreuvePratiqueFCLModel,
        "categorie_aeronef",
        "B",
        compte_rendu.CategorieAeronef.BALLON,
    ),
    (carnet.VolModel, "type_exploitation", "MP", carnet.TypeExploitation.MP),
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


def _nested_model(annotation: Any) -> type[BaseModel] | None:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return None if annotation is InvalidProperty else annotation
    for argument in typing.get_args(annotation):
        found = _nested_model(argument)
        if found is not None:
            return found
    return None


def _document_models(model: type[BaseModel]) -> list[type[BaseModel]]:
    """Renvoie le modèle et ses sous-modèles, hors `InvalidProperty`."""
    models = [model]
    for field in model.model_fields.values():
        nested = _nested_model(field.annotation)
        if nested is not None and nested not in models:
            models.extend(_document_models(nested))
    return list(dict.fromkeys(models))


def test_dsac_types_match_supported_document_types():
    declared = [t.value for t in SupportedDocumentType if t.value.startswith("dsac_")]

    assert sorted(declared) == DSAC_TYPES


@pytest.mark.parametrize("type_name", DSAC_TYPES)
def test_resolve_dsac_schema(type_name):
    schema = resolve_extract_schema(type_name)

    assert isinstance(schema, BaseDocumentTypeSchema)
    assert schema.type == type_name
    assert schema.name
    assert schema.description
    assert schema.document_model.__name__.endswith("Model")

    json_schema = schema.get_json_schema_dict()
    assert set(json_schema["properties"]) == set(schema.document_model.model_fields)
    assert not _contains_key_recursively(json_schema, "metrics")


@pytest.mark.parametrize("type_name", DSAC_TYPES_WITH_NESTED_MODELS)
def test_dsac_nested_models_are_exported_without_metrics(type_name):
    schema = resolve_extract_schema(type_name)
    nested_models = _document_models(schema.document_model)[1:]

    json_schema = schema.get_json_schema_dict()

    assert nested_models
    for nested_model in nested_models:
        definition = json_schema["$defs"][nested_model.__name__]
        assert set(definition["properties"]) == set(nested_model.model_fields)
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


@pytest.mark.parametrize("type_name", DSAC_TYPES)
def test_dsac_list_fields_are_evaluated(type_name):
    schema = resolve_extract_schema(type_name)

    for model in _document_models(schema.document_model):
        for name, field in model.model_fields.items():
            if typing.get_origin(field.annotation) is not list:
                continue
            metric = field.json_schema_extra["metrics"]
            assert metric != Metric.SKIP, f"{model.__name__}.{name}"
            if _nested_model(field.annotation) is not None:
                assert metric == Metric.DEEP_EQUALITY, f"{model.__name__}.{name}"


@pytest.mark.parametrize(("model", "field_name", "raw_value", "expected"), ENUM_FIELDS)
def test_dsac_closed_value_fields_are_enums(model, field_name, raw_value, expected):
    value = getattr(model(**{field_name: raw_value}), field_name)

    assert isinstance(value, Enum)
    assert value is expected

    with pytest.raises(ValidationError):
        model(**{field_name: "valeur_hors_liste"})


def test_dsac_carnet_de_vol_nested_fuzzy_date():
    model = carnet.CarnetDeVolModel(
        vols=[
            carnet.VolModel(date_vol="08/10/2026"),
            carnet.VolModel(date_vol="2026-02-29"),
        ],
        seances_simulateur=[carnet.SeanceSimulateurModel(date_seance="2026-02-29")],
    )

    assert model.vols[0].date_vol == date(2026, 10, 8)
    assert model.vols[1].date_vol == INVALID_DATE
    assert model.seances_simulateur[0].date_seance == INVALID_DATE


def test_dsac_certificat_theorique_nested_fuzzy_date():
    model = theorique.CertificatTheoriqueFCLModel(
        licences_visees=["LAPL", "PPL"],
        date_reussite="04.03.2026",
        epreuves=[
            theorique.EpreuveTheoriqueModel(
                matiere="Air Law", date_epreuve="2026-02-29"
            ),
        ],
    )

    assert model.licences_visees == ["LAPL", "PPL"]
    assert model.date_reussite == date(2026, 3, 4)
    assert model.epreuves[0].date_epreuve == INVALID_DATE


def test_dsac_licence_navigant_fcl_nested_fuzzy_date():
    model = licence.LicencePilotePartFCLModel(
        qualifications=[
            licence.QualificationModel(
                libelle="SEP terrestre",
                date_epreuve="20/05/2025",
                valide_jusqu_au="2026-02-29",
            )
        ],
    )

    assert model.qualifications[0].date_epreuve == date(2025, 5, 20)
    assert model.qualifications[0].valide_jusqu_au == INVALID_DATE
