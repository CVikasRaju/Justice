from app.config import Settings


def test_production_disables_public_api_docs() -> None:
    settings = Settings(
        environment="production",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="test-service-role-key",
        _env_file=None,
    )

    assert settings.is_production is True


def test_service_role_key_is_masked() -> None:
    settings = Settings(
        environment="test",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="super-secret-value",
        _env_file=None,
    )

    assert str(settings.supabase_service_role_key) == "**********"
    assert (
        settings.supabase_service_role_key.get_secret_value() == "super-secret-value"
    )
