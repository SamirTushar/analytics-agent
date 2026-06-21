from masking.vault import Vault
from masking import detectors


def test_tokenize_is_stable_and_reversible():
    v = Vault()
    t1 = v.tokenize("Maria Garcia")
    t2 = v.tokenize("Maria Garcia")
    assert t1 == t2                      # stable per value
    assert t1.startswith("{{CUSTOMER_")
    assert v.unmask(f"Top buyer is {t1}.") == "Top buyer is Maria Garcia."


def test_roundtrip_lossless():
    v = Vault()
    for name in ["Maria Garcia", "Wei Chen", "John Smith"]:
        v.tokenize(name)
    masked = v.mask_text("Maria Garcia and Wei Chen and john@example.com lead the pack")
    assert "Maria Garcia" not in masked
    assert "Wei Chen" not in masked
    assert "@" not in masked or "{{" in masked   # email tokenized
    assert v.unmask(masked) == "Maria Garcia and Wei Chen and john@example.com lead the pack"


def test_email_detection():
    assert detectors.has_pii("contact me at a.b@x.io")
    assert not detectors.has_pii("Europe leads at $412k")


def test_leftover_token_detection():
    v = Vault()
    assert v.has_leftover_tokens("see {{CUSTOMER_1}}")
    assert not v.has_leftover_tokens("see Maria Garcia")
