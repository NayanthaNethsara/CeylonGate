import re

NIC_PATTERN = re.compile(r"\b(?:\d{9}[VvXx]|\d{12})\b")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+94|0)7\d{8}(?!\d)")
PASSPORT_PATTERN = re.compile(r"\b[NnPp]\d{7,8}\b")
INTERNAL_ID_PATTERN = re.compile(r"\b(?:pbk|usr|cses)_[a-f0-9]{8,32}\b")
PII_TOKEN_PATTERN = re.compile(r"<PII:(?:NIC|PHONE|PASSPORT)_\d+>")
