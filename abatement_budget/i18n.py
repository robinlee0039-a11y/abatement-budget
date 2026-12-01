"""Presentation-only localization; numeric models and field names stay stable."""
from __future__ import annotations


_ENGLISH = {
    "声明生命周期口径后必须提供币种、币值年和评价年数": "declared lifecycle accounting requires currency, currency year and evaluation years",
    "声明生命周期口径后，所有行必须完整填写五项口径字段": "once lifecycle accounting is declared, every row must provide all five accounting fields",
    "仅接受 operational 或 cradle_to_grave；不接受观察期作为完整生命周期": "expected operational or cradle_to_grave; an observation period is not a complete lifecycle",
    "必须为 complete；不接受缺项或截短观察期": "must be complete; incomplete or truncated observation periods are not accepted",
    "仅接受 well_to_wheel 或 split": "expected well_to_wheel or split",
    "生命周期接受 cutoff 或 avoided_burden；operational 使用 not_applicable": "cradle_to_grave requires cutoff or avoided_burden; operational requires not_applicable",
    "必须是有限数字": "must be a finite number",
    "不得为负数": "must not be negative",
    "必须大于零": "must be greater than zero",
    "绝对值需小于 10^15，最多 8 位小数": "absolute value must be below 10^15, with at most 8 decimal places",
    "不得为空": "must not be empty",
    "必须为正整数": "must be a positive integer",
    "措施清单为空": "The measure list is empty",
    "重复措施 ID": "Duplicate measure ID",
    "所有措施须使用相同且完整的口径（不可混用或部分缺失）": "all measures must use the same complete basis; mixed or partly missing values are not allowed",
    "缺少列": "missing columns",
    "表头列名重复": "duplicate column names in the header",
    "列数与表头不一致": "the number of columns differs from the header",
    "无法读取": "Cannot read",
    "精确 Pareto 状态超过": "Exact Pareto states exceed",
    "；请减少互斥组或明确提高 --max-states": "; reduce the number of groups or explicitly increase --max-states",
    "状态及扩展上限必须为正整数": "State and expansion limits must be positive integers",
    "精确搜索在组": "Exact search in group",
    " 超过扩展上限 ": " exceeds the expansion limit ",
    "；请减少输入规模或提高 --max-expansions": "; reduce the input size or increase --max-expansions",
    "mode 须为 budget 或 target": "mode must be budget or target",
    "预算模式必须指定 budget": "Budget mode requires a budget",
    "目标模式必须指定 target": "Target mode requires a target",
    "在给定前期预算及互斥约束下，最大可达减排量低于目标": "The target exceeds the maximum achievable abatement under the upfront budget and mutually exclusive choices",
}


def localize_error(error: BaseException | str | None, language: str = "zh") -> str | None:
    """Translate built-in messages, preserving file paths, IDs and user data.

    API users can call this function or ``exception.localized('en')``. It does
    not reinterpret units, translate user-entered measure names, or change
    exception classes. OS errors are rendered by error number, independent of
    the operating system's display language.
    """
    if language not in {"zh", "en"}:
        raise ValueError("language must be zh or en")
    if error is None:
        return None
    if language == "zh":
        return str(error)
    os_error = error if isinstance(error, OSError) else getattr(error, "__cause__", None)
    if isinstance(os_error, OSError):
        return f"File operation failed (OS error {os_error.errno}): {os_error.filename or ''}"
    message = str(error)
    for source in sorted(_ENGLISH, key=len, reverse=True):
        message = message.replace(source, _ENGLISH[source])
    return message
