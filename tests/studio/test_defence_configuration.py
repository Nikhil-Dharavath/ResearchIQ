
import pytest
from pydantic import ValidationError

from app.studio.configurations.defence_intelligence import (
    DEFENCE_INTELLIGENCE_CONFIG,
    DefenceIntelligenceConfig,
)


def test_defence_configuration_has_expected_identity():
    config = DEFENCE_INTELLIGENCE_CONFIG

    assert config.config_id == "defence_intelligence"
    assert config.version == "1.0.0"
    assert config.jurisdiction == "India"


def test_defence_configuration_covers_required_entities():
    config = DEFENCE_INTELLIGENCE_CONFIG

    assert "company" in config.entity_types
    assert "government_contract" in config.entity_types
    assert "product" in config.entity_types


def test_official_sources_have_highest_priority():
    config = DEFENCE_INTELLIGENCE_CONFIG

    assert config.source_hierarchy[0] == "official_government"


def test_configuration_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        DefenceIntelligenceConfig(
            unknown_field="not_allowed"
        )


def test_configuration_is_immutable():
    with pytest.raises(ValidationError):
        DEFENCE_INTELLIGENCE_CONFIG.version = "2.0.0"
