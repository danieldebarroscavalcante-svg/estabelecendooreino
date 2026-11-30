"""Brazilian registration standards: CPF, phone, CEP and states."""

import re

import httpx

UFS = frozenset(
    {"AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA"}
    | {"PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"}
)
VIACEP_URL = "https://viacep.com.br/ws/{cep}/json/"


def digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def valid_cpf(value: str | None) -> bool:
    cpf = digits(value)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for size in (9, 10):
        total = sum(int(d) * w for d, w in zip(cpf[:size], range(size + 1, 1, -1), strict=True))
        check = (total * 10) % 11 % 10
        if check != int(cpf[size]):
            return False
    return True


def format_cpf(cpf: str) -> str:
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def normalize_phone(value: str | None) -> str | None:
    """Keep digits only, without the country code 55. Brazilian numbers have 10 or 11 digits with the area code."""
    number = digits(value)
    if not number:
        return None
    if len(number) in (12, 13) and number.startswith("55"):
        number = number[2:]
    return number if len(number) in (10, 11) else None


def lookup_cep(cep: str, timeout: float = 3.0) -> dict | None:
    """Address of a CEP from ViaCEP. Returns None when the CEP does not exist or the service fails,
    so the screen falls back to manual typing."""
    cep = digits(cep)
    if len(cep) != 8:
        return None
    try:
        response = httpx.get(VIACEP_URL.format(cep=cep), timeout=timeout)
        data = response.json() if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None
    if not data or data.get("erro"):
        return None
    return {
        "cep": cep,
        "street": data.get("logradouro") or "",
        "district": data.get("bairro") or "",
        "city": data.get("localidade") or "",
        "state": data.get("uf") or "",
    }
