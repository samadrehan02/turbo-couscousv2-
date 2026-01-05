import re

PLACEHOLDER_PATTERN = re.compile(r"\{\{(\w+)\}\}")

ALLOWED_KEYS = {
    "insurer_id",
    "company_name",
    "sector_name",
    "comma_separated_sector_names",
}

def resolve_sql_template(
    sql_template: str,
    *,
    insurer_id=None,
    company_name=None,
    sector_name=None,
):
    params: list = []

    def replace(match: re.Match) -> str:
        key = match.group(1)

        if key not in ALLOWED_KEYS:
            raise ValueError(f"Unknown SQL template placeholder: {key}")

        if key == "insurer_id":
            if insurer_id is None:
                raise ValueError("insurer_id required but not provided")
            params.append(insurer_id)
            return "?"

        if key == "company_name":
            if company_name is None:
                raise ValueError("company_name required but not provided")
            params.append(company_name)
            return "?"

        if key == "sector_name":
            if sector_name is None:
                raise ValueError("sector_name required but not provided")
            params.append(f"%{sector_name}%")
            return "?"

        if key == "comma_separated_sector_names":
            if sector_name is None:
                raise ValueError("sector_name required but not provided")

            sectors = [s.strip() for s in sector_name.split(",") if s.strip()]
            if not sectors:
                raise ValueError("No valid sector names provided")

            params.extend(sectors)
            return ",".join("?" for _ in sectors)

        raise ValueError(f"Unhandled placeholder: {key}")

    sql = PLACEHOLDER_PATTERN.sub(replace, sql_template)
    return sql, params
