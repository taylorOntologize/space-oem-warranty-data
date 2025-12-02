# Space OEM Warranty Data Generator

A Python tool for generating synthetic warranty claims data for a spaceship parts manufacturer. This tool creates realistic, structured CSV datasets perfect for data analysis tutorials, testing, and demonstrations.

## Features

- **Realistic Data Generation**: Uses Google's Gemini Flash 2.5 API to generate natural language content (customer complaints, technician notes, descriptions)
- **Referential Integrity**: Maintains proper relationships between all tables
- **Comprehensive Validation**: Validates all business rules and constraints
- **Configurable**: Customize row counts for each table via CLI parameters
- **Reproducible**: Optional seed parameter for consistent results
- **Cost-Efficient**: Implements caching and batch processing to minimize API calls

## Installation

### Prerequisites

- Python 3.8+ (project configured for 3.13+)
- [uv](https://github.com/astral-sh/uv) package manager

### Setup

1. Clone or download this repository

2. Install dependencies using `uv`:
```bash
uv sync
```

3. Set up your Gemini API key:

   Create a `.env` file in the project root:
   ```bash
   echo 'GEMINI_API_KEY=your-api-key-here' > .env
   ```
   
   Get your API key from: https://aistudio.google.com/app/apikey
   
   Alternatively, you can set it as an environment variable:
   ```bash
   export GEMINI_API_KEY="your-api-key-here"
   ```
   
   Or pass it via CLI:
   ```bash
   python main.py generate --api-key "your-api-key-here"
   ```

## Quick Start

Generate the default dataset:
```bash
python main.py generate
```

Generate with custom row counts:
```bash
python main.py generate \
  --oem-count 10 \
  --models-count 50 \
  --parts-count 150 \
  --batches-count 800 \
  --claims-count 5000
```

Generate with a seed for reproducibility:
```bash
python main.py generate --seed 42
```

Generate without LLM (uses fallback text):
```bash
python main.py generate --no-llm
```

Validate existing CSV files:
```bash
python main.py validate --data-dir output
```

## Data Model

The tool generates five related CSV tables:

```mermaid
erDiagram
    oem_customers ||--o{ spacecraft_models : manufactures
    spacecraft_models ||--o{ warranty_claims : has
    parts ||--o{ production_batches : produced_in
    parts ||--o{ warranty_claims : failed_part
    production_batches ||--o{ warranty_claims : from_batch
    oem_customers ||--o{ warranty_claims : submitted_by

    oem_customers {
        int oem_id PK
        string oem_name
        string region
        text oem_description
    }

    spacecraft_models {
        int model_id PK
        int oem_id FK
        string model_name
        string ship_role
        int start_service_year
        int end_service_year
        text model_description
    }

    parts {
        int part_id PK
        string part_number
        string part_category
        text part_description
    }

    production_batches {
        int batch_id PK
        int part_id FK
        string production_facility
        date production_date
        string shift_code
        int quantity_produced
        text quality_notes
    }

    warranty_claims {
        string claim_id PK
        int oem_id FK
        int model_id FK
        int part_id FK
        int batch_id FK
        string hull_id
        int spacecraft_service_year
        date commission_date
        date failure_date
        string failure_mode
        text customer_complaint
        text technician_notes
        string claim_status
        int flight_hours_at_failure
        decimal labor_cost_credits
        decimal material_cost_credits
        boolean under_warranty
        string service_station_code
        text resolution_summary
    }
```

## Data Dictionary

### oem_customers.csv

Spaceship OEM customers of the parts manufacturer.

| Column            | Type   | Description                                                     |
| ----------------- | ------ | --------------------------------------------------------------- |
| `oem_id`          | int    | Primary key, unique identifier                                  |
| `oem_name`        | string | Name of the OEM (e.g., "Orion Dynamics", "NovaForge Shipyards") |
| `region`          | string | Operating region (e.g., "Sol System", "Core Worlds")            |
| `oem_description` | text   | Brief description of the OEM's specialty (LLM-generated)        |

### spacecraft_models.csv

Spacecraft models produced by each OEM.

| Column               | Type      | Description                                           |
| -------------------- | --------- | ----------------------------------------------------- |
| `model_id`           | int       | Primary key, unique identifier                        |
| `oem_id`             | int       | Foreign key to `oem_customers.oem_id`                 |
| `model_name`         | string    | Model name (LLM-generated)                            |
| `ship_role`          | string    | Ship role (Freighter, Shuttle, Explorer, etc.)        |
| `start_service_year` | int       | Year the model entered service (2220-2240)            |
| `end_service_year`   | int\|NULL | Year the model was retired (NULL if still in service) |
| `model_description`  | text      | Technical specifications (LLM-generated)              |

**Validation Rules:**
- `end_service_year` must be >= `start_service_year` or NULL
- Every `oem_id` must exist in `oem_customers`

### parts.csv

Spaceship parts supplied by the manufacturer.

| Column             | Type   | Description                                                                                                                    |
| ------------------ | ------ | ------------------------------------------------------------------------------------------------------------------------------ |
| `part_id`          | int    | Primary key, unique identifier                                                                                                 |
| `part_number`      | string | Synthetic alphanumeric part number (e.g., "SP-FTL-88341-A")                                                                    |
| `part_category`    | string | Category: Propulsion, FTL Drive, Life Support, Power System, Navigation, Hull & Structure, Environmental Control, Sensor Suite |
| `part_description` | text   | Technical description with specifications (LLM-generated)                                                                      |

### production_batches.csv

Batches in which parts were manufactured.

| Column                | Type   | Description                                            |
| --------------------- | ------ | ------------------------------------------------------ |
| `batch_id`            | int    | Primary key, unique identifier                         |
| `part_id`             | int    | Foreign key to `parts.part_id`                         |
| `production_facility` | string | Facility name (e.g., "Orbital Yard A", "Luna Plant B") |
| `production_date`     | date   | Date within the last 5-10 years                        |
| `shift_code`          | string | Shift identifier (Alpha, Beta, Gamma, Delta)           |
| `quantity_produced`   | int    | Number of parts produced (50-5,000)                    |
| `quality_notes`       | text   | Production quality control notes (LLM-generated)       |

**Validation Rules:**
- Every `part_id` must exist in `parts`
- `production_date` should be before any `failure_date` referencing this batch

### warranty_claims.csv

Central fact table for warranty/service claims.

| Column                    | Type      | Description                                                    |
| ------------------------- | --------- | -------------------------------------------------------------- |
| `claim_id`                | string    | Primary key (e.g., "WC-30001")                                 |
| `oem_id`                  | int       | Foreign key to `oem_customers.oem_id`                          |
| `model_id`                | int       | Foreign key to `spacecraft_models.model_id`                    |
| `part_id`                 | int       | Foreign key to `parts.part_id`                                 |
| `batch_id`                | int\|NULL | Foreign key to `production_batches.batch_id` (NULL if unknown) |
| `hull_id`                 | string    | Synthetic spacecraft hull identifier (17-character format)     |
| `spacecraft_service_year` | int       | Year of service (must match model's service years)             |
| `commission_date`         | date      | Date spacecraft entered active service                         |
| `failure_date`            | date      | Date the part failed in service                                |
| `failure_mode`            | string    | Failure mode (dependent on part category)                      |
| `customer_complaint`      | text      | Customer description of the problem (LLM-generated)            |
| `technician_notes`        | text      | Technical diagnostic notes (LLM-generated)                     |
| `claim_status`            | string    | Status: Approved, Rejected, or Pending                         |
| `flight_hours_at_failure` | int       | Hours of operation before failure (50-50,000)                  |
| `labor_cost_credits`      | decimal   | Labor cost in credits (0 for rejected claims)                  |
| `material_cost_credits`   | decimal   | Material cost in credits (0 for rejected claims)               |
| `under_warranty`          | boolean   | Whether the claim was under warranty                           |
| `service_station_code`    | string    | Service station code (e.g., "SS-042", "ORB-19")                |
| `resolution_summary`      | text      | Brief summary of resolution (LLM-generated)                    |

**Validation Rules:**
- All foreign keys must reference existing records
- `failure_date` must be >= `commission_date`
- `spacecraft_service_year` must be between model's `start_service_year` and `end_service_year` (if not NULL)
- `failure_mode` must match the part's category
- Rejected claims must have `labor_cost_credits` = 0 and `material_cost_credits` = 0
- `production_date` of referenced batch must be <= `failure_date`

## CLI Commands

### `generate`

Generate the full dataset as CSV files.

**Options:**
- `--output-dir`, `-o`: Directory to write CSV files to (default: `output`)
- `--oem-count`: Number of OEM customers (default: 8)
- `--models-count`: Number of spacecraft models (default: 35)
- `--parts-count`: Number of parts (default: 100)
- `--batches-count`: Number of production batches (default: 500)
- `--claims-count`: Number of warranty claims (default: 3000)
- `--seed`, `-s`: Random seed for reproducible results
- `--api-key`: Gemini API key (overrides `GEMINI_API_KEY` env var)
- `--no-llm`: Skip LLM generation and use fallback text
- `--debug`: Enable debug logging

**Example:**
```bash
python main.py generate \
  --output-dir my_data \
  --claims-count 5000 \
  --seed 42 \
  --debug
```

### `validate`

Validate existing CSV files for referential integrity and business rules.

**Options:**
- `--data-dir`, `-d`: Directory containing CSV files (default: `output`)
- `--debug`: Enable debug logging

**Example:**
```bash
python main.py validate --data-dir my_data
```

## Example Queries

### Using pandas

```python
import pandas as pd

# Load data
oem = pd.read_csv('output/oem_customers.csv')
models = pd.read_csv('output/spacecraft_models.csv')
parts = pd.read_csv('output/parts.csv')
batches = pd.read_csv('output/production_batches.csv')
claims = pd.read_csv('output/warranty_claims.csv')

# Join claims with related tables
claims_with_details = claims.merge(
    oem, on='oem_id', suffixes=('', '_oem')
).merge(
    models, on='model_id', suffixes=('', '_model')
).merge(
    parts, on='part_id', suffixes=('', '_part')
)

# Analyze claims by part category
category_stats = claims_with_details.groupby('part_category').agg({
    'claim_id': 'count',
    'labor_cost_credits': 'sum',
    'material_cost_credits': 'sum',
    'flight_hours_at_failure': 'mean'
}).round(2)

print(category_stats)

# Find most common failure modes
failure_mode_counts = claims['failure_mode'].value_counts()
print(failure_mode_counts.head(10))

# Calculate total warranty costs by OEM
oem_costs = claims_with_details.groupby('oem_name').agg({
    'labor_cost_credits': 'sum',
    'material_cost_credits': 'sum'
}).round(2)
oem_costs['total_cost'] = oem_costs['labor_cost_credits'] + oem_costs['material_cost_credits']
print(oem_costs.sort_values('total_cost', ascending=False))
```

### Using SQL (SQLite example)

```sql
-- Create tables and load CSV data
.mode csv
.import output/oem_customers.csv oem_customers
.import output/spacecraft_models.csv spacecraft_models
.import output/parts.csv parts
.import output/production_batches.csv production_batches
.import output/warranty_claims.csv warranty_claims

-- Analyze claims by part category
SELECT 
    p.part_category,
    COUNT(wc.claim_id) as claim_count,
    SUM(wc.labor_cost_credits + wc.material_cost_credits) as total_cost,
    AVG(wc.flight_hours_at_failure) as avg_flight_hours
FROM warranty_claims wc
JOIN parts p ON wc.part_id = p.part_id
GROUP BY p.part_category
ORDER BY claim_count DESC;

-- Find OEMs with highest warranty costs
SELECT 
    o.oem_name,
    COUNT(wc.claim_id) as claim_count,
    SUM(wc.labor_cost_credits + wc.material_cost_credits) as total_cost
FROM warranty_claims wc
JOIN oem_customers o ON wc.oem_id = o.oem_id
WHERE wc.claim_status = 'Approved'
GROUP BY o.oem_name
ORDER BY total_cost DESC;

-- Analyze failure rates by production facility
SELECT 
    pb.production_facility,
    COUNT(DISTINCT pb.batch_id) as batch_count,
    COUNT(wc.claim_id) as claim_count,
    CAST(COUNT(wc.claim_id) AS FLOAT) / COUNT(DISTINCT pb.batch_id) as claims_per_batch
FROM production_batches pb
LEFT JOIN warranty_claims wc ON pb.batch_id = wc.batch_id
GROUP BY pb.production_facility
ORDER BY claims_per_batch DESC;
```

## LLM API Usage and Costs

The tool uses Google's Gemini Flash 2.5 API to generate realistic text content. Here's what gets generated:

- **OEM descriptions**: Brief descriptions of each OEM
- **Spacecraft model names and descriptions**: Technical model information
- **Part descriptions**: Technical specifications for parts
- **Customer complaints**: Realistic customer-reported issues
- **Technician notes**: Professional diagnostic reports
- **Quality notes**: Production quality control notes
- **Resolution summaries**: How claims were resolved

### Cost Optimization Features

- **Caching**: Identical prompts are cached to avoid duplicate API calls
- **Batch Processing**: Multiple items generated per API call where possible
- **Thinking Budget**: Uses `thinking_budget=0` for simple text generation (faster/cheaper)
- **Fallback Mode**: Use `--no-llm` flag to skip API calls entirely

### Estimated Costs

For a typical dataset (8 OEMs, 35 models, 100 parts, 500 batches, 3000 claims):
- **With LLM**: ~50-100 API calls, approximately $0.01-0.05 USD
- **Without LLM**: $0 (uses fallback text)

Actual costs depend on:
- Number of rows generated
- Cache hit rate
- Gemini API pricing (check current rates)

## Output Files

The tool generates the following files in the output directory:

- `oem_customers.csv` - OEM customer data
- `spacecraft_models.csv` - Spacecraft model data
- `parts.csv` - Parts catalog
- `production_batches.csv` - Production batch records
- `warranty_claims.csv` - Warranty claims (main fact table)
- `data_validation_report.txt` - Statistics and validation report
- `generation_log.txt` - Generation parameters and configuration

## Project Structure

```
space-oem-warranty-data/
├── main.py              # CLI application entry point
├── constants.py         # Configuration constants
├── models.py            # Pydantic data models
├── llm_client.py        # Gemini API client with retry logic
├── generators.py        # Data generation functions
├── validators.py        # Validation functions
├── csv_writer.py        # CSV writing and statistics
├── pyproject.toml       # Project dependencies
└── README.md            # This file
```

## Development

### Running Tests

The project includes validation functions that can be used for testing:

```bash
python main.py generate --seed 42
python main.py validate
```

### Adding New Features

1. **New Tables**: Add models to `models.py`, generators to `generators.py`, and validators to `validators.py`
2. **New LLM Content**: Add methods to `llm_client.py` and call from generators
3. **New Validation Rules**: Add checks to `validators.py`

## License

This project is provided as-is for educational and tutorial purposes.

## Contributing

Contributions welcome! Please ensure:
- Code follows PEP 8 style guidelines
- Type hints are used throughout
- Docstrings follow Google or NumPy format
- All validation rules are enforced
- LLM API calls are optimized for cost

## Troubleshooting

### API Key Issues
- Ensure `GEMINI_API_KEY` is set or passed via `--api-key`
- Check that your API key has access to Gemini Flash 2.5

### Validation Errors
- Review `data_validation_report.txt` for detailed error messages
- Ensure referential integrity constraints are met
- Check date ranges and business rule violations

### Performance Issues
- Use `--no-llm` for faster generation without API calls
- Reduce row counts for initial testing
- Check network connectivity for API calls

## Support

For issues or questions, please check:
1. The validation report in the output directory
2. Debug logs (use `--debug` flag)
3. Error messages in the console output

