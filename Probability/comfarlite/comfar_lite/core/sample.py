"""Example project used at first start."""
from .model import CapexItem, OpexItem, Product, Project


def sample_project() -> Project:
    return Project(
        name="Sample manufacturing plant",
        products=[
            Product("Product A", "t", 1200.0, 10000.0, 700.0),
            Product("Product B", "t", 800.0, 5000.0, 450.0),
        ],
        capex=[
            CapexItem("Land", 500_000.0, 0),
            CapexItem("Buildings", 3_000_000.0, 20),
            CapexItem("Machinery", 8_000_000.0, 10),
            CapexItem("Pre-production costs", 500_000.0, 5),
        ],
        opex=[
            OpexItem("Salaries", 1_200_000.0),
            OpexItem("Maintenance", 500_000.0),
            OpexItem("Overheads", 400_000.0),
        ],
    )
