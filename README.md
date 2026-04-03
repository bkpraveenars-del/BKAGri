# PHENOVISTA -- Agricultural Plant Breeding Data Analysis Platform

> "Creativity is the greatest rebellion in existence." -- Osho

> "When you have the power of silence, solutions emerge on their own." -- Brahma Kumaris

---

## About

PHENOVISTA is a comprehensive agricultural data analysis platform designed for plant breeding research. It provides a modern web interface for uploading experimental datasets, running statistical analyses, generating publication-ready reports, and leveraging AI-assisted interpretation of results.

## Features (28 Analyses)

1. Descriptive Statistics
2. Analysis of Variance (ANOVA)
3. Correlation Analysis
4. Principal Component Analysis (PCA)
5. Cluster Analysis
6. Regression Analysis
7. Path Coefficient Analysis
8. Genetic Variability Analysis (GCV/PCV)
9. Heritability Estimation
10. Genetic Advance Prediction
11. Stability Analysis (AMMI)
12. GGE Biplot Analysis
13. Diallel Analysis (Griffing's Method)
14. Line x Tester Analysis
15. Generation Mean Analysis
16. Heterosis Analysis
17. Combining Ability Analysis
18. Character Association Analysis
19. Divergence Analysis (D-squared)
20. Selection Index
21. Augmented Design Analysis
22. Alpha Lattice Design Analysis
23. Split-Plot Analysis
24. Strip-Plot Analysis
25. Multi-Environment Trial (MET) Analysis
26. Genotype x Environment Interaction
27. Drought/Stress Tolerance Indices
28. Quality Trait Analysis

## Tech Stack

**Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, Celery, Pandas, SciPy, Statsmodels, Scikit-learn

**Frontend:** Next.js 14, React 18, TypeScript, Tailwind CSS, Shadcn/UI, Recharts

**Infrastructure:** PostgreSQL 16, Redis 7, Docker, MailHog

**AI:** Anthropic Claude API for result interpretation and report generation

## Brand Colors

| Role       | Color   | Hex       |
|------------|---------|-----------|
| Primary    | Green   | `#16A34A` |
| Secondary  | Amber   | `#F59E0B` |
| Accent     | Sky     | `#0EA5E9` |
| Dark       | Slate   | `#1E293B` |
| Light      | Stone   | `#F5F5F4` |

## Quick Start

### Prerequisites

- Docker and Docker Compose installed on your machine.

### Steps

1. Clone the repository:

```bash
git clone <repo-url> BKAGri
cd BKAGri
```

2. Create your environment file:

```bash
cp .env.example .env
# Edit .env and set APP_SECRET_KEY and ANTHROPIC_API_KEY
```

3. Start all services:

```bash
docker-compose up -d
```

4. Access the application:

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000/docs
- **MailHog UI:** http://localhost:8025

### Stopping

```bash
docker-compose down
```

To also remove volumes (database data, uploads, exports):

```bash
docker-compose down -v
```

## License

Proprietary. All rights reserved.
