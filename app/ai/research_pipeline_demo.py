
from app.ai.research_pipeline import research_company

from app.configurations.tenderiq import (
    TENDERIQ_QUALIFICATION_CONFIG,
)
from app.services.qualification_adapter import (
    build_qualification_request,
)
from app.services.qualification_service import qualify_company


source_material = """

Company: SunPeak Energy

SunPeak Energy is an Indian solar EPC company.

The company has completed 25 MW of commercial and
industrial rooftop solar projects.

Its services include engineering, procurement,
installation and commissioning of solar systems.

The company operates from Hyderabad.

The supplied material does not mention government
tender participation or the existence of a dedicated
bidding team.
"""


# Stage 1: Research the company using the TenderIQ configuration.
result = research_company(
    source_material,
    TENDERIQ_QUALIFICATION_CONFIG,
)


print("\nSTRUCTURED RESEARCH OUTPUT:\n")
print(result["extraction"].model_dump_json(indent=2))


print("\nEVIDENCE VALIDATION:")

if result["is_valid"]:
    print("All evidence quotations passed validation.")
else:
    print("Some evidence quotations failed validation.")

    for error in result["evidence_errors"]:
        print("-", error)


print("\nAGGREGATED EVIDENCE:\n")

if result["aggregation"] is not None:
    print(
        result["aggregation"].model_dump_json(indent=2)
    )
else:
    print("Aggregation skipped: evidence validation failed.")


print("\nTOKEN USAGE:")
print(result["usage"])


print("\nQUALIFICATION ASSESSMENT:\n")

if result["aggregation"] is not None:

    qualification_request = build_qualification_request(
        company_id=1,
        aggregation=result["aggregation"],
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    qualification = qualify_company(
        qualification_request,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    print(
        qualification.model_dump_json(indent=2)
    )

else:
    print("Qualification skipped: evidence validation failed.")
