from abc import ABC, abstractmethod

class ResearchTask(ABC):
    def __init__(self, task_id, company_id, status):
        self.task_id = task_id
        self.company_id = company_id
        self.status = status
        self.error = None

    @abstractmethod
    def execute(self):
        pass


class CompanyDiscoveryTask(ResearchTask):
    def execute(self):
        print("Researching company information")



class TenderActivityTask(ResearchTask):
    def execute(self):
        print("Researching Tender Activity")
        raise ConnectionError("Research API connection timed out")



class CapabilityResearchTask(ResearchTask):
    def execute(self):
        print("Researching capability research")

