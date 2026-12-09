
import duckdb

from datetime import datetime, timezone


DB_PATH = "live.duckdb"
WINDOW_DAYS = 30

SEVERITY_VALUES = {
    "critical": 100,
    "high": 75,
    "medium": 50,
    "low": 25
}

RISK_LEVELS = [
    (24, "Low"),
    (49, "Moderate"),
    (74, "High"),
    (100, "Critical")
]


def normalise(value):
    """Normalise department and service names."""
    if value is None:
        return "unknown"

    value = str(value).strip().lower()

    return value if value else "unknown"


def classify_risk(score):
    """Convert a numeric exposure score into a rating."""
    if score is None:
        return "Insufficient data"

    for maximum, label in RISK_LEVELS:
        if score <= maximum:
            return label

    return "Critical"


def calculate_exposure_score(findings):
    """
    Calculate average observed detection severity.

    This is an exposure indicator, not a probability
    of a security breach.
    """
    severity_scores = [
        SEVERITY_VALUES[normalise(item["severity"])]
        for item in findings
        if normalise(item["severity"]) in SEVERITY_VALUES
    ]

    if not severity_scores:
        return None

    return round(
        sum(severity_scores) / len(severity_scores),
        2
    )


def calculate_visibility_score(devices):
    """
    Calculate the percentage of discovered devices
    without an assigned department.
    """
    if not devices:
        return None

    unknown = sum(
        1
        for device in devices
        if normalise(device["department"]) == "unknown"
    )

    return round(
        (unknown / len(devices)) * 100,
        2
    )


def load_data(db_path=DB_PATH, window_days=WINDOW_DAYS):
    """Load detection and device evidence from DuckDB."""

    if window_days < 1:
        raise ValueError("window_days must be at least 1")

    con = duckdb.connect(db_path, read_only=True)

    try:
        detections = con.execute(
            """
            SELECT
                ts,
                service,
                department,
                type,
                severity,
                detector
            FROM detections
            WHERE ts >= current_timestamp - (? * INTERVAL '1 day')
            """,
            [window_days]
        ).fetchdf().to_dict("records")

        devices = con.execute(
            """
            SELECT
                device,
                department
            FROM devices
            """
        ).fetchdf().to_dict("records")

        return detections, devices

    finally:
        con.close()


def build_components(findings, devices):
    """Keep exposure and visibility as separate indicators."""

    return {
        "exposure": calculate_exposure_score(findings),
        "unapproved_services": None,
        "repeated_exposure": None,
        "visibility_gaps": calculate_visibility_score(devices)
    }


def get_risk_recommendations(components):
    """Generate recommendations from available evidence."""

    recommendations = []

    exposure = components.get("exposure")
    visibility = components.get("visibility_gaps")

    if exposure is not None and exposure >= 75:
        recommendations.append(
            "Investigate high or critical sensitive-data exposure."
        )

    elif exposure is not None and exposure >= 50:
        recommendations.append(
            "Review sensitive-data exposure patterns and investigate higher-severity findings."
        )

    if visibility is not None and visibility >= 25:
        recommendations.append(
            "Assign discovered devices to their correct departments."
        )

    if components.get("unapproved_services") is None:
        recommendations.append(
            "Configure an approved AI-services policy before assessing service compliance."
        )

    return recommendations


def build_risk_result(name, findings, devices):
    """Build a risk assessment for an organisation or department."""

    components = build_components(findings, devices)

    # Only observed detection severity contributes to the rating.
    score = components["exposure"]

    return {
        "name": name,
        "score": score,
        "rating": classify_risk(score),
        "confidence": "Limited",
        "detection_count": len(findings),
        "device_count": len(devices),
        "components": components,
        "recommendations": get_risk_recommendations(components),
        "scoring_note": (
            "Rating is based on average observed detection severity. "
            "It is not a probability of a security breach."
        )
    }


def calculate_risk(db_path=DB_PATH, window_days=WINDOW_DAYS):
    """
    Calculate organisation-wide and department-level
    exposure ratings.
    """

    detections, devices = load_data(db_path, window_days)

    # Organisation-wide assessment.
    organisation = build_risk_result(
        "Organisation",
        detections,
        devices
    )

    # Group detections by normalised department.
    department_groups = {}

    for finding in detections:
        department = normalise(finding["department"])

        if department != "unknown":
            department_groups.setdefault(
                department, []
            ).append(finding)

    # Group devices by normalised department.
    device_groups = {}

    for device in devices:
        department = normalise(device["department"])

        if department != "unknown":
            device_groups.setdefault(
                department, []
            ).append(device)

    # Build department assessments.
    departments = []

    for department, findings in sorted(department_groups.items()):
        department_devices = device_groups.get(
            department, []
        )

        result = build_risk_result(
            department.title(),
            findings,
            department_devices
        )

        departments.append(result)

    # Keep unassigned findings and devices visible.
    unassigned_findings = [
        finding
        for finding in detections
        if normalise(finding["department"]) == "unknown"
    ]

    unassigned_devices = [
        device
        for device in devices
        if normalise(device["department"]) == "unknown"
    ]

    unassigned = build_risk_result(
        "Unassigned / Unknown",
        unassigned_findings,
        unassigned_devices
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window_days": window_days,
        "organisation": organisation,
        "departments": departments,
        "unassigned": unassigned,
        "limitations": [
            "Approved AI services have not yet been configured.",
            "Historical DNS sightings are not included in this initial score.",
            "Detection counts do not establish that a data breach occurred.",
            "Department ratings depend on accurate department assignments.",
            "Risk thresholds are provisional project-defined values.",
            "Ratings use average detection severity, not breach probability."
        ]
    }
