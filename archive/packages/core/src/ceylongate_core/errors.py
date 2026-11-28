def _collect_exception_messages(exc: BaseException, seen: set[str], collected: list[str]) -> None:
    if isinstance(exc, BaseExceptionGroup):
        for child in exc.exceptions:
            _collect_exception_messages(child, seen, collected)
        return

    text = str(exc).strip()
    detail = f"{type(exc).__name__}: {text}" if text else type(exc).__name__
    if detail not in seen:
        seen.add(detail)
        collected.append(detail)


def format_exception_detail(exc: BaseException) -> str:
    seen: set[str] = set()
    collected: list[str] = []
    _collect_exception_messages(exc, seen, collected)
    return "; ".join(collected) or type(exc).__name__
