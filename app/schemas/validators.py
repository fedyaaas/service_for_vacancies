def collapse_spaces(value: str) -> str:
    words = []
    current = []
    for char in value:
        if char.isspace():
            if current:
                words.append("".join(current))
                current = []
        else:
            current.append(char)
    if current:
        words.append("".join(current))
    if not words:
        raise ValueError("Значение не может состоять из одних пробелов")
    return " ".join(words)


def check_password_strength(value: str) -> str:
    has_letter = False
    has_digit = False
    for char in value:
        if char.isspace():
            raise ValueError("Пароль не должен содержать пробелы")
        if char.isalpha():
            has_letter = True
        elif char.isdigit():
            has_digit = True
    if not (has_letter and has_digit):
        raise ValueError("Пароль должен содержать и буквы, и цифры")
    return value


def normalize_full_name(value: str) -> str:
    words = []
    for word in collapse_spaces(value).split(" "):
        for char in word:
            if not char.isalpha() and char not in "-'":
                raise ValueError(f"Недопустимый символ в имени: «{char}»")
        parts = []
        for part in word.split("-"):
            parts.append(part[:1].upper() + part[1:])
        words.append("-".join(parts))
    return " ".join(words)


def clean_cover_letter(value: str | None) -> str | None:
    if value is None:
        return None
    lines: list[str] = []
    for line in value.splitlines():
        line = line.strip()
        # пустую строку оставляем, только если перед ней был текст
        if line or (lines and lines[-1] != ""):
            lines.append(line)
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) or None
