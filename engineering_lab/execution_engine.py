
class ResearchExecutionEngine:

    def __init__(self, tasks):
        self.tasks = tasks
        
        

    def run(self):
        for task in self.tasks:
            task.status = "running"
            try:
                task.execute()
            except Exception as e:
                self.error = e
                task.status = "failed"
                task.error = str(e)
            else:
                task.status = "completed"



            
            


