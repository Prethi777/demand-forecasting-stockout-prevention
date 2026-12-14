"""End-to-end pipeline entrypoint for Project 2."""

from src.data_prep import main as run_data_prep
from src.forecasting import main as run_forecasting
from src.generate_diagrams import main as run_diagrams
from src.inventory import main as run_inventory


def main() -> None:
    print("=== Step 1: Architecture & Methodology Diagrams ===")
    run_diagrams()
    print("\n=== Step 2: M5 Filtering, Reshaping & SQL EDA ===")
    run_data_prep()
    print("\n=== Step 3: 28-Day Rolling Forecast Evaluation ===")
    run_forecasting()
    print("\n=== Step 4: Safety Stock, ROP & Stock-Out Simulation ===")
    run_inventory()
    print("\nProject 2 pipeline complete.")


if __name__ == "__main__":
    main()
