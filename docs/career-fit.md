# ShiftLedger career fit

Research checked on December 21, 2026. The three employer-hosted postings below displayed application options when checked. They illustrate relevant engineering skills for entry-level and associate Python/backend roles, with applied AI infrastructure as a secondary focus. Availability and eligibility may change.

## Skills targeted by the project

Implementation status is tracked in the README; the descriptions below include the planned evaluation milestone until that milestone is verified.

- **Backend engineering:** Python, FastAPI request validation and endpoints, SQLite persistence, atomic report writes, immutable reference versions, error handling and automated tests.
- **Data monitoring:** compare numeric input distributions against frozen reference samples using empirical two-sample Kolmogorov–Smirnov (KS) distance and changes in missing-value rates. Record the reference version and retain report summaries for reproducibility.
- **Evaluation:** compare the detector with a standardized mean-shift baseline on identical, deterministically generated synthetic windows. Freeze thresholds after calibration and assess held-out scenarios using confusion counts and per-case outcomes, including false alerts and missed shifts.
- **Engineering communication:** document input requirements, statistical assumptions, limitations, API contracts and reproducible setup. Dependence-only changes with stable marginal distributions illustrate a limitation of univariate monitoring.

The project addresses changes in observed input distributions, which can motivate further investigation of a downstream model. Measuring model degradation requires evidence about predictions and outcomes. ShiftLedger uses synthetic data and contains no trained model or production performance evidence. Its comparison uses operational cutoffs and does not establish statistical significance. The career alignment below reflects the skills in the postings and supports no claims about hiring outcomes.

## Employer evidence

### Capgemini — Junior Python Developer

- **Location and level:** Iași, Romania. Permanent position, posted December 12, 2026. The title is junior and the employer classifies the vacancy under experienced professionals. The posting requires at least two years of overall IT experience, including a year of Python development, and excellent French and English communication.
- **Relevant requirements:** Python applications, API and backend integration, relational databases and SQL fundamentals, unit testing, documentation and debugging. Familiarity with frameworks including FastAPI and test tools such as pytest is advantageous.
- **ShiftLedger fit:** The service gives a concrete example of developing Python API components, validating inputs, persisting results in a relational database and testing statistical and HTTP behavior. Its local SQLite implementation provides relational database experience at project scale. The role's work experience, language and enterprise integration requirements remain separate eligibility considerations.

[Official Capgemini posting](https://careers.capgemini.com/job/Iasi-Junior-Python-Developer/1427338033/)

### impact.com — Associate Data Platform Engineer

- **Location and level:** Cape Town, South Africa, with two office days per week. The posting describes an early-career role, prefers one to three years of relevant experience and asks applicants about at least two years of experience and work eligibility in South Africa.
- **Relevant requirements:** tested Python and Scala pipeline code, SQL, data quality checks for anomalies and missing data, monitoring and debugging. The broader platform uses distributed data processing, orchestration and Google Cloud.
- **ShiftLedger fit:** Numeric drift and missingness checks, versioned reference inputs and persisted report summaries demonstrate basic monitoring, validation and reproducible analysis. The project exercises these skills in a local service. This role also calls for experience or willingness to learn Spark, Kafka, Airflow, Scala and cloud platform operations.

[Official impact.com posting](https://job-boards.greenhouse.io/impact/jobs/8902721002)

### Striveworks — Junior Machine Learning Engineer

- **Location and level:** Austin, Texas, United States, hybrid/on-site, with up to 25% travel. The posting requires a relevant bachelor's degree, zero to two years of experience, US citizenship and eligibility and willingness to obtain and maintain a security clearance.
- **Relevant requirements:** strong Python and ML library familiarity, software engineering fundamentals and exposure to model development. Personal software projects, exploratory data analysis, testing and observability are desirable. The company describes ongoing model assurance and drift management in its platform context.
- **ShiftLedger fit:** The project provides a bounded example of input monitoring, repeatable scenario-based evaluation, statistical reasoning and API design. It is adjacent to ML observability, while this vacancy also expects model development exposure and an additional systems programming language. Drift management describes the wider product; the posting does not identify the KS method as a role requirement.

[Official Striveworks posting](https://job-boards.greenhouse.io/striveworks/jobs/8002515003)

Together, these postings make backend implementation and testing the project's primary career evidence, with statistical data monitoring and reproducible evaluation adding a complementary applied AI infrastructure skill.
