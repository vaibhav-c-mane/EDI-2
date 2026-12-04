"""Domain exception raised by the service layer and converted to JSON by main.py."""


class ServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def not_found(entity: str, entity_id: int) -> ServiceError:
    return ServiceError(404, f"{entity} with id {entity_id} was not found.")
