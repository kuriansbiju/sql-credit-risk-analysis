# Credit Risk Analysis & Probability-of-Default Model

**PostgreSQL · Python · scikit-learn · 2.26 million Lending Club loans**

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)

This project covers the kind of work a bank's credit risk analytics team does. I took a raw 1.1 GB file of Lending Club loans and loaded it into a PostgreSQL schema I designed. I analysed default rates in SQL, then built a logistic regression that estimates each loan's **probability of default (PD)**. Finally, I used the loans' real dollar outcomes to work out where to set the approval cut-off.

## Key results

| | |
|---|---|
| **Data engineered** | 2,260,668 loans × 145 columns, loaded into PostgreSQL through a staging → clean-table pipeline |
| **Model performance** | **ROC-AUC 0.726** on an out-of-time test set (373k loans from 2015), and **0.686** without Lending Club's own grade |
| **Analytical finding** | Verified-income borrowers defaulted *more* (23.9% vs 14.8%). Most of that gap comes from Lending Club verifying riskier applicants more often, not from verification itself |
| **Business output** | The cost-minimising approval cut-off ranges from **0.10 to 0.25** (rejecting 19% to 69% of applicants), depending on the assumed cost of turning away a good borrower |

## Highlights

- **Leak-free modelling.** The split is by time (train on 2007–14, test on 2015). Only information known when the loan was issued is used, and scaling is fitted on the training set only.
- **Careful target definition.** Loans that hadn't finished (`Current`, `Late`, `In Grace Period`) are excluded, along with loans issued after 2015. Their outcomes are unknown, and keeping them would bias the default rate downwards.
- **Confounding analysis.** I tested two explanations for a surprising SQL result, first in SQL and then by comparing model coefficients.
- **Cost-based cut-off.** The cut-off comes from estimated dollar losses rather than the default of 0.5, with a sensitivity analysis on the assumption the data can't settle.
- **Honest limitations.** Calibration, cost assumptions and data gaps are written down rather than hidden.

---

## Pipeline

```mermaid
flowchart LR
    A[(Kaggle CSV<br/>2.26M loans, 1.1 GB)] --> B[staging_loans<br/>all TEXT, no constraints]
    B --> C[customers]
    B --> D[loans]
    C --- D
    D --> E[SQL analysis<br/>default rates, confounding]
    D --> F[Python PD model<br/>logistic regression]
    F --> G[Cut-off selection<br/>using dollar costs]
```

## Repository structure

```
sql/
  01_create_tables.sql      schema: staging table, customers, loans
  02_load_data.sql          CSV import and the transform into clean tables
  03_analysis_queries.sql   validation checks and default-rate analysis
notebooks/
  pd_model.ipynb            PD model, evaluation, calibration, cut-off and cost analysis
scripts/
  make_figures.py           rebuilds the charts in figures/ from the notebook's results
figures/                    charts used in this README
```

The raw CSV isn't included, because it's about 1.1 GB and it isn't my data.

---

## 1. Data

Lending Club loan data from Kaggle: [adarshsng/lending-club-loan-data-csv](https://www.kaggle.com/datasets/adarshsng/lending-club-loan-data-csv). It has 2,260,668 loans and 145 columns.

In this version, the `id` and `member_id` columns are empty for every row, probably stripped to anonymise the file before it was shared. That means there's no way to tell whether two loans belong to the same person.

## 2. Database design

```mermaid
erDiagram
    customers ||--|| loans : "customer_id"
    customers {
        int customer_id PK
        varchar home_ownership
        varchar zip_code
        varchar addr_state
    }
    loans {
        int loan_id PK
        int customer_id FK
        decimal loan_amnt
        text term
        decimal int_rate
        varchar grade
        text purpose
        date issue_d
        text loan_status
        decimal dti
        decimal annual_inc
        text verification_status
        varchar emp_length
    }
```

- **`staging_loans`** holds every raw column as `TEXT`, with no constraints, so a single odd value can't stop the import.
- **`customers`** and **`loans`** are the cleaned, typed tables, linked by a foreign key.
- Fields that are measured again at each application (income, debt-to-income, delinquencies, employment length) live in `loans`, because a second application could show different values. Only `home_ownership`, `zip_code` and `addr_state` stay in `customers`.
- Because `id` and `member_id` were unusable, both tables use generated (`SERIAL`) keys. To make sure each customer row lines up with its loan row, I added a row number to the staging table and used it as `customer_id` in both inserts. Two separately generated key sequences wouldn't be guaranteed to match.

In practice `customers` has one row per loan, so the data can't tell me anything about repeat borrowers.

## 3. Loading the data, and what went wrong

The first import failed with `unterminated CSV quoted field`. I assumed the file was malformed and spent a while cleaning it with pandas. The real cause was pgAdmin's import settings: the escape character was an apostrophe instead of a double quote, which broke on values like `"Waiter, Maitre D'"`. Setting it to `"` fixed the import, and the pandas step turned out to be unnecessary.

I also found `dti = -1` in two rows, an impossible value standing in for "missing", and set those to `NULL`.

## 4. Defining a default

| Label | `loan_status` values |
|---|---|
| **Default (1)** | `Charged Off`, `Default`, `Does not meet the credit policy. Status:Charged Off` |
| **Not default (0)** | `Fully Paid`, `Does not meet the credit policy. Status:Fully Paid` |
| **Excluded** | `Current`, `In Grace Period`, `Late (16-30 days)`, `Late (31-120 days)`: no outcome yet, so labelling them either way would be a guess |

## 5. What the SQL showed

Default rate among resolved loans:

- **By grade:** rises steadily from 6.1% (A) to 49.8% (G), so Lending Club's grading does put loans in order of risk.
- **By home ownership:** rent 23.4%, own 20.8%, mortgage 17.3%.
- **By purpose:** small business is highest at 29.9%, wedding lowest at 12.4%.
- **By year:** 26.2% in 2007, about 14% in 2009, then rising from 15.6% in 2013 to 24.3% in 2016. The 2017 and 2018 figures aren't reliable, because only about 36% and 10% of those loans have resolved. The recent loans that have resolved are mostly ones that settled quickly, which pulls the default rate down.

### The income verification puzzle

Verified loans defaulted *more* than unverified ones (23.9% against 14.8%). I checked two possible explanations:

- **Loan age.** Restricting to loans issued before 2016 shrank the gap only slightly (21.3% against 13.5%).
- **Grade.** Within each grade, the gap was much smaller at the better grades (A: 0.9 points, B: 1.5, C: 2.4). By my rough calculation, grade accounts for about 60% of the raw difference. Lending Club seems to have verified riskier loans more often.

The model coefficients tell the same story:

![Verification coefficient shrinks once grade is controlled for](figures/verification_confounding.png)

Verified loans were still somewhat riskier within every grade, and I can't say why from this data.

## 6. The default model

- **Training data:** resolved loans issued before 2016 (about 825,500). I stopped at 2015 because later loans are mostly unresolved.
- **Split by time:** the model trains on 2007–2014 loans (452,133) and is tested on 2015 loans (373,408). A bank uses a model on loans it hasn't made yet, so a random split would let it learn from the future.
- **Features:** loan amount, term, interest rate, grade, purpose, debt-to-income, delinquencies, income, employment length, home ownership and verification status. There is also a flag for missing employment length, because those loans defaulted at 23.7% against 18.2%.
- **No leakage:** nothing that's only known after a loan starts (like payments received) is used. Numeric columns are standardised with training-set statistics only.

### Results (ROC-AUC on the 2015 test loans)

| Model | ROC-AUC |
|---|---|
| With `grade` and `int_rate` | **0.726** |
| Without them (main model) | **0.686** |

I treat the version without them as the main model. `grade` is Lending Club's own risk score, and `int_rate` is largely set from it, so leaving them out shows what borrower and loan details predict on their own. That version keeps about 83% of the full model's improvement over a random guess (0.5).

![Coefficients of the main model](figures/coefficients.png)

The coefficients match what the SQL found. Small-business and educational loans carry the most risk, and higher income lowers it.

### Calibration

The model that includes grade predicts an average default rate of 16.6% on the 2015 loans, but the actual rate was 20.2%. The training period's rate was 17.1%. So the model ranks loans reasonably well, but its probabilities run low and shouldn't be read as literal default rates without recalibrating.

## 7. Choosing a cut-off

At a cut-off of 0.5 the model flags almost nothing (recall 1.2%, precision 62.6%). At 0.2, recall is 55.6% with precision 36.9%.

![Trade-off between missed defaults and rejected good loans](figures/cutoff_tradeoff.png)

To pick a cut-off, I estimated the cost of each kind of mistake from the pre-2016 loans' own outcomes:

- **Approving a loan that defaults:** about **$5,985** on average (unpaid principal less recoveries, net of the interest earned before default).
- **Rejecting a loan that would have been repaid:** at most about **$2,691**, the average interest on a fully repaid loan. That's before funding and servicing costs, which the data doesn't include.

Since the second figure is an upper bound, I tested it at 100%, 50% and 25% of gross interest:

| Rejection cost (share of gross interest) | Best cut-off | Applicants rejected |
|---|---|---|
| 100% | 0.25 | 19% |
| 50% | 0.15 | 47% |
| 25% | 0.10 | 69% |

**So the right cut-off depends on a business assumption the data can't settle.** The cut-off and cost analysis uses the model that includes grade. I haven't repeated it on the main model yet.

## Limitations

- This is Lending Club data, not a bank's, and the cost figures are rough.
- Funding and servicing costs aren't included, and every loan is treated as average-sized.
- The model's probabilities run low (see Calibration).
- Loans from 2016 onwards are excluded because their outcomes are mostly unknown.
- I only used origination-time features I picked myself. The raw file has others (for example `revol_util` and `inq_last_6mths`) that I haven't tried yet.

## What I'd do next

- Add more origination-time features and see how much of the gap to the grade model closes.
- Recalibrate the probabilities (Platt scaling or isotonic regression).
- Estimate loss given default (LGD) and exposure at default (EAD), to move from "will it default?" to **expected loss**.
- Build a Tableau dashboard from the SQL results.

---

## Running it

1. Download the CSV from Kaggle and put it somewhere outside the repo.
2. Create a database called `credit_risk_db` in PostgreSQL and run `sql/01_create_tables.sql`.
3. Import the CSV into `staging_loans`, using pgAdmin's Import tool or the `\copy` command in `sql/02_load_data.sql`. Set both the quote and escape characters to `"`.
4. Run the rest of `sql/02_load_data.sql`, then `sql/03_analysis_queries.sql`.
5. Install the Python dependencies and open the notebook. It asks for your Postgres password when it runs and doesn't save it.

```bash
pip install -r requirements.txt
```

```bash
jupyter notebook notebooks/pd_model.ipynb
```

To rebuild the README charts (no database needed):

```bash
python scripts/make_figures.py
```

## License

[MIT](LICENSE)
