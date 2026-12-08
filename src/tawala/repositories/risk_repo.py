"""Risk repository module for managing risks.

Provides the RiskRepository class for CRUD operations on risks.
"""
from tawala.types.risk import Risk, RiskCreate, RiskUpdate
from tawala.utils.http import HttpClient


class RiskRepository:
    """Repository for managing risks in the Tawala platform.
    
    Provides methods for creating, retrieving, listing, and updating risks.
    
    Attributes:
        http: HTTP client for making API requests.
        logger: Optional logger for logging RiskRepository operations.
    """
    
    def __init__(self, http: HttpClient, logger=None):
        """Initialize the Risk repository.
        
        Args:
            http: HTTP client instance for making requests.
            logger: Optional logger for logging RiskRepository operations.
        """
        self.http = http
        self.logger = logger

    def list(self) -> list[Risk]:
        """Retrieve all risks.
        
        Returns:
            List of Risk objects.
        """
        
        if self.logger:
            self.logger.debug("GET /risks")
        
        response = self.http.get("/risks")
        return [Risk.model_validate(model) for model in response]

    def create(self, data: RiskCreate) -> Risk:
        """Create a new risk.
        
        Args:
            data: RiskCreate object with risk details.
            
        Returns:
            Risk object with the created risk.
        """
        
        if self.logger:
            self.logger.debug("POST /risks")
        
        response = self.http.post("/risks", json=data.model_dump(mode="json", exclude={"id"}))
        return Risk.model_validate(response)
    
    def get(self, id: str) -> Risk:
        """Retrieve a specific risk by ID.
        
        Args:
            id: The unique identifier of the risk.
            
        Returns:
            Risk object for the specified risk.
        """
        
        if self.logger:
            self.logger.debug(f"GET /risks/{id}")
        
        response = self.http.get(f"/risks/{id}")
        return Risk.model_validate(response)
    
    def update(self, id: str, data: RiskUpdate | Risk | dict) -> Risk:
        """Update an existing risk.
        
        Args:
            id: The unique identifier of the risk to update.
            data: Risk object with updated risk details.
            
        Returns:
            Risk object with the updated risk.
        """
        
        if self.logger:
            self.logger.debug(f"PUT /risks/{id}")
        
        payload = data if isinstance(data, dict) else data.model_dump(
            mode="json", exclude={"id"}, exclude_unset=True,
        )
        response = self.http.put(
            f"/risks/{id}",
            json=payload,
        )
        return Risk.model_validate(response)