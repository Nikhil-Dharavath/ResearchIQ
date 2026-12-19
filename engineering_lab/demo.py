from .research_tasks import (
    CompanyDiscoveryTask,
    TenderActivityTask,
    CapabilityResearchTask
)

from .execution_engine import ResearchExecutionEngine

tasks = [
    CompanyDiscoveryTask("T001", "C001", "pending"),
    TenderActivityTask("T002", "C001", "pending"),
    CapabilityResearchTask("T003", "C001", "pending")
]

engine = ResearchExecutionEngine(tasks)

engine.run()

for task in tasks:
    print(task.task_id, task.status, task.error)