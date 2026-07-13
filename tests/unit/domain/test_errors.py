from modular_rag.domain.errors import DomainError


def test_domain_error_exposes_stable_code_and_safe_message() -> None:
    error = DomainError(
        code="MODEL_TIMEOUT",
        safe_message="模型暂时不可用",
        details={"provider": "test"},
    )

    assert error.code == "MODEL_TIMEOUT"
    assert str(error) == "模型暂时不可用"
    assert error.details == {"provider": "test"}
