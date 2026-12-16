import re


def version_cache_suffix(params_like) -> str:
    """Return the cache-key suffix for the selected Index-TTS webui version."""
    version = int(params_like.get("index_version", 1))
    return "" if version == 1 else f"-v{version}"


def parse_emo_vector(value) -> list[float] | None:
    """Parse the eight Index-TTS emotion sliders saved by the settings window."""
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    parts = [
        part.strip() for part in text.replace("，", ",").replace("、", ",").split(",")
    ]
    if parts[-1] == "":
        parts.pop()
    if len(parts) != 8:
        raise ValueError("Index-TTS emotion vector must contain exactly 8 numbers.")
    try:
        vector = [float(part) for part in parts]
    except ValueError as e:
        raise ValueError("Index-TTS emotion vector must contain only numbers.") from e
    if any(not 0 <= number <= 1 for number in vector):
        raise ValueError("Index-TTS emotion vector values must be between 0 and 1.")
    return None if all(number == 0 for number in vector) else vector


def parse_emo_weight(value) -> float:
    """Parse the weight Index-TTS applies to an emotion vector."""
    text = "" if value is None else str(value).strip()
    if not text:
        return 0.65
    try:
        weight = float(text)
    except ValueError as e:
        raise ValueError("Index-TTS emotion weight must be a number.") from e
    if not 0 <= weight <= 1:
        raise ValueError("Index-TTS emotion weight must be between 0 and 1.")
    return weight


def is_role_emotion_role(role) -> bool:
    """Return whether a role name can be represented by the line format."""
    return isinstance(role, str) and not (
        not role
        or role != role.strip()
        or role.startswith("#")
        or "=" in role
        or "＝" in role
        or len(role.splitlines()) != 1
    )


def _role_emotion_lines(text, default_weight=0.65):
    parsed = []
    value = "" if text is None else str(text)
    for line_number, raw_line in enumerate(value.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # 角色名是参考音频文件名，只按第一个等号拆分，全角符号只在值中替换
        match = re.search("[=＝]", line)
        if not match:
            raise ValueError(
                f"Index-TTS role emotion line {line_number} must contain '='."
            )
        role = line[:match.start()].strip()
        value_text = line[match.end():].strip().replace("＝", "=").replace("；", ";")
        if not role:
            raise ValueError(
                f"Index-TTS role emotion line {line_number} must have a role name."
            )
        if value_text.count(";") > 1:
            raise ValueError(
                f"Index-TTS role emotion line {line_number} has too many weights."
            )
        vector_text, separator, weight_text = value_text.partition(";")
        try:
            vector = parse_emo_vector(vector_text)
            if vector_text.strip() == "":
                raise ValueError(
                    "Index-TTS emotion vector must contain exactly 8 numbers."
                )
            if separator and not weight_text.strip():
                raise ValueError("Index-TTS emotion weight must be a number.")
            weight = parse_emo_weight(weight_text if separator else default_weight)
        except ValueError as e:
            raise ValueError(
                f"Index-TTS role emotion line {line_number}: {e}"
            ) from e
        parsed.append((line_number, role, vector, weight, bool(separator)))
    return parsed


def parse_role_emotions(
    text, default_weight=0.65,
) -> dict[str, tuple[list[float], float] | None]:
    """Parse per-role Index-TTS emotion vectors and optional weights."""
    emotions = {}
    for line_number, role, vector, weight, _explicit_weight in _role_emotion_lines(
        text, default_weight
    ):
        if role in emotions:
            raise ValueError(
                f"Index-TTS role emotion line {line_number} duplicates role '{role}'."
            )
        emotions[role] = None if vector is None else (vector, weight)
    return emotions


def set_role_emotion(text, role, emotion) -> str:
    """Set or remove one role while preserving every other input line."""
    value = "" if text is None else str(text)
    # 先校验整个设置，避免编辑一个角色时意外修复无关文本
    parse_role_emotions(value)

    if not is_role_emotion_role(role):
        raise ValueError("Index-TTS role name cannot be represented in the setting.")

    replacement = None
    if emotion is not None:
        vector, weight = emotion
        vector_text = ",".join(str(number) for number in vector)
        replacement = f"{role} = {vector_text}"
        if weight is not None:
            replacement += f" ; {weight}"
        parse_role_emotions(replacement)

    line_number = None
    for number, saved_role, _vector, _weight, _explicit in _role_emotion_lines(value):
        if saved_role == role:
            line_number = number
            break

    lines = value.splitlines(keepends=True)
    if line_number is not None:
        index = line_number - 1
        if replacement is None:
            del lines[index]
        else:
            line_without_ending = lines[index].splitlines(keepends=False)[0]
            ending = lines[index][len(line_without_ending):]
            lines[index] = replacement + ending
        result = "".join(lines)
    elif replacement is None:
        result = value
    else:
        plain_lines = value.splitlines(keepends=False)
        has_final_line_ending = bool(value) and lines[-1] != plain_lines[-1]
        separator = "" if not value or has_final_line_ending else "\n"
        result = f"{value}{separator}{replacement}"

    # 显式保持此约束，以防解析器接受的格式日后发生变化
    parse_role_emotions(result)
    return result


def index_emotion(params_like) -> tuple[list[float], float] | None:
    """Return the emotion request used by Index-TTS V2 and V2.5."""
    if int(params_like.get("index_version", 1)) <= 0:
        return None
    vector = parse_emo_vector(params_like.get("index_emo_vector", ""))
    if vector is None:
        return None
    return vector, parse_emo_weight(params_like.get("index_emo_weight", 0.65))


def index_emotion_for_role(
    params_like, role
) -> tuple[list[float], float] | None:
    """Return a role override or the global Index-TTS emotion request."""
    if int(params_like.get("index_version", 1)) <= 0:
        return None
    role_emotions = parse_role_emotions(
        params_like.get("index_role_emotions", ""),
        params_like.get("index_emo_weight", 0.65),
    )
    role_name = "" if role is None else str(role).strip()
    if role_name in role_emotions:
        return role_emotions[role_name]
    return index_emotion(params_like)


def emotion_cache_suffix(params_like, role=None) -> str:
    """Return the cache-key suffix for the emotion effective for a role."""
    emotion = (
        index_emotion(params_like)
        if role is None
        else index_emotion_for_role(params_like, role)
    )
    if emotion is None:
        return ""
    vector, weight = emotion
    return f"-{','.join(str(value) for value in vector)}-{weight}"
