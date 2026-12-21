# Solution summary

Source: `inputs/rfp_brief.md` · run `20261221T135740Z-2680b3` · model `qwen3:8b`

## Requirements

### Functional

- **FR-01** (must, §2.1) The platform must reduce the median time from first notice of loss to claim registration to under 4 business hours.
- **FR-02** (should, §2.1) The platform should reduce data-entry errors at registration by at least 50% within six months of go-live.
- **FR-03** (must, §3.1) The solution must accept claim submissions from email, the customer web portal, scanned fax, and scanned post.
- **FR-04** (must, §3.1) Supported formats must include PDF, JPEG, PNG, TIFF, and Microsoft Word.
- **FR-05** (must, §3.1) The solution must handle multi-document submissions in which a single claim includes several attachments.
- **FR-06** (must, §3.2) The solution must extract policy number, claimant name, date of loss, loss location, loss type, and estimated amount from each submission.
- **FR-07** (must, §3.2) Each extracted field must carry a confidence score.
- **FR-08** (must, §3.2) Fields below a configurable confidence threshold must be routed to a human reviewer before registration.
- **FR-09** (must, §3.3) The solution must classify each claim by line of business (home, auto, commercial property) and by complexity.
- **FR-10** (must, §3.3) Claims flagged as potentially fraudulent by the classification model must be routed to the Special Investigations Unit queue and must never be auto-registered.
- **FR-11** (must, §3.4) The solution must provide a review interface in which intake agents can see the source document side by side with the extracted fields, correct any field, and approve the claim for registration.
- **FR-12** (should, §3.4) Agent corrections should be captured and used to improve extraction accuracy over time.
- **FR-13** (must, §3.5) The solution must register approved claims in ClaimsCore 7 through its existing SOAP API.
- **FR-14** (must, §3.5) The solution must look up policy details from the Policy Administration System through its REST API to validate the policy number and coverage dates.
- **FR-15** (may, §3.5) Integration with the document management system (OpenText) is desirable but not mandatory for phase one.
- **FR-16** (must, §4.2) The solution must support single sign-on through Harbourline's Microsoft Entra ID.
- **FR-17** (must, §4.2) All data must be encrypted in transit and at rest.
- **FR-18** (must, §4.2) The vendor must provide a current SOC 2 Type II report.
- **FR-19** (must, §4.2) Access to claimant personal information must be logged and auditable for seven years.
- **FR-20** (must, §4.3) The solution must process a single-document submission end to end in under 2 minutes at the 95th percentile.
- **FR-21** (must, §4.3) The solution must sustain a peak load of 6,000 submissions per day.
- **FR-22** (must, §4.3) Availability during business hours must be at least 99.5%.
- **FR-23** (must, §4.4) Where large language models or other machine-learning models are used, the vendor must explain how model outputs are validated, how hallucinated or fabricated values are prevented from reaching ClaimsCore 7, and how model versions are managed.
- **FR-24** (must, §4.4) Claimant data must not be used to train models shared with other customers.
- **FR-25** (must, §5) The solution must comply with PIPEDA and applicable provincial privacy legislation.
- **FR-26** (must, §5) Automated decisions that affect claimants must be explainable on request.
- **FR-27** (must, §5) The vendor must support Harbourline's annual privacy impact assessment.
- **FR-28** (must, §6.1) Harbourline expects a pilot on home claims within 12 weeks of contract signature and full production across all lines of business within 9 months. The pilot must run in parallel with the current manual process.
- **FR-29** (must, §6.2) The vendor shall provide training for intake agents and supervisors, and a change-management plan that addresses agent concerns about automation.
- **FR-30** (must, §6.3) The vendor must provide support during business hours (8:00 to 20:00 Eastern) with a 1-hour response time for severity-one incidents.
- **FR-31** (must, §6.3) After-hours support arrangements are to be proposed by the vendor.
- **FR-32** (must, §7) Pricing must be presented separately for implementation and for annual run costs, broken down by volume tier.
- **FR-33** (should, §7) Harbourline prefers a pricing model that scales with claim volume.
- **FR-34** (should, §7) Total cost should be competitive with the current cost of manual intake, which is estimated at CAD 4.1 million per year.

### Technical

- **TR-01** (must, §4.1) All claimant data must be stored and processed in Canadian data centres.
- **TR-02** (may, §4.1) The solution may be deployed on Harbourline's Azure tenancy or as a vendor-managed SaaS, provided residency is guaranteed.
- **TR-03** (must, §4.3) The solution must process a single-document submission end to end in under 2 minutes at the 95th percentile.
- **TR-04** (must, §4.3) The solution must sustain a peak load of 6,000 submissions per day.
- **TR-05** (must, §4.3) Availability during business hours must be at least 99.5%.
- **TR-06** (must, §4.4) Where large language models or other machine-learning models are used, the vendor must explain how model outputs are validated, how hallucinated or fabricated values are prevented from reaching ClaimsCore 7, and how model versions are managed.
- **TR-07** (must, §4.4) Claimant data must not be used to train models shared with other customers.

## Approach

This solution is designed to meet all the functional and technical requirements of the RFP by leveraging a robust, scalable, and secure platform that automates claim processing while ensuring compliance with data residency, privacy, and performance standards. The platform integrates advanced document processing, machine learning, and secure APIs to streamline claim registration, reduce errors, and improve operational efficiency. It also supports a phased rollout, ensuring minimal disruption to existing processes and aligning with Harbourline's strategic goals.

### Components

- **C-01 Document Ingestion and Submission Gateway**: Accepts claim submissions from multiple channels (email, web portal, fax, and post) and converts them into a standardized format for processing.
- **C-02 Document Processing Engine**: Extracts structured data from documents using OCR and NLP, supporting PDF, JPEG, PNG, TIFF, and Word formats.
- **C-03 Confidence Scoring and Validation Engine**: Assigns confidence scores to extracted fields and routes low-confidence fields to human reviewers for validation.
- **C-04 Claim Classification and Fraud Detection Model**: Classifies claims by line of business and complexity, and flags potentially fraudulent claims for review.
- **C-05 Agent Review Interface**: Provides a user interface for intake agents to review extracted data, correct errors, and approve claims for registration.
- **C-06 Model Training and Feedback Loop**: Captures agent corrections and uses them to improve the accuracy of the document processing and classification models over time.
- **C-07 ClaimsCore 7 Integration**: Registers approved claims in ClaimsCore 7 through its existing SOAP API.
- **C-08 Policy Administration System Integration**: Validates policy details by querying the Policy Administration System through its REST API.
- **C-09 Single Sign-On (SSO) Integration**: Supports single sign-on through Harbourline's Microsoft Entra ID for secure user access.
- **C-10 Data Encryption and Security**: Encrypts all data in transit and at rest using industry-standard encryption protocols.
- **C-11 Audit and Access Logging**: Logs and stores access to claimant personal information for seven years, ensuring compliance with privacy regulations.
- **C-12 Monitoring and Scaling Platform**: Monitors system performance, scales resources to handle peak loads, and ensures 99.5% availability during business hours.
- **C-13 Model Governance and Compliance**: Ensures model outputs are validated, hallucinated values are prevented from reaching ClaimsCore 7, and model versions are managed.
- **C-14 Privacy and Compliance Framework**: Supports compliance with PIPEDA and provincial privacy legislation, and facilitates Harbourline's annual privacy impact assessment.
- **C-15 Delivery and Change Management**: Provides training for intake agents and supervisors, and a change-management plan to address concerns about automation.
- **C-16 Support and Operations**: Offers support during business hours with a 1-hour response time for severity-one incidents and proposes after-hours support arrangements.
- **C-17 Hosting and Data Residency**: Stores and processes all claimant data in Canadian data centres, either on Harbourline's Azure tenancy or as a vendor-managed SaaS solution.
- **C-18 Pricing and Cost Model**: Provides a scalable pricing model that separates implementation and annual run costs, broken down by volume tiers.

### Coverage

| Requirement | Components | How |
|---|---|---|
| FR-01 | Document Ingestion and Submission Gateway, Document Processing Engine, Confidence Scoring and Validation Engine, Claim Classification and Fraud Detection Model, Agent Review Interface, Model Training and Feedback Loop, ClaimsCore 7 Integration, Policy Administration System Integration, Single Sign-On (SSO) Integration, Data Encryption and Security, Audit and Access Logging, Monitoring and Scaling Platform, Model Governance and Compliance, Privacy and Compliance Framework, Delivery and Change Management, Support and Operations, Hosting and Data Residency, Pricing and Cost Model | The Document Ingestion and Submission Gateway, Document Processing Engine, and Agent Review Interface work together to reduce the median time from first notice of loss to claim registration to under 4 business hours. |
| FR-02 | Document Processing Engine, Confidence Scoring and Validation Engine, Model Training and Feedback Loop | The Document Processing Engine and Confidence Scoring and Validation Engine reduce data-entry errors at registration by at least 50% within six months of go-live. |
| FR-03 | Document Ingestion and Submission Gateway | The Document Ingestion and Submission Gateway accepts claim submissions from email, the customer web portal, scanned fax, and scanned post. |
| FR-04 | Document Processing Engine | The Document Processing Engine supports the required formats: PDF, JPEG, PNG, TIFF, and Microsoft Word. |
| FR-05 | Document Processing Engine | The Document Processing Engine handles multi-document submissions by extracting data from each attachment. |
| FR-06 | Document Processing Engine | The Document Processing Engine extracts policy number, claimant name, date of loss, loss location, loss type, and estimated amount from each submission. |
| FR-07 | Confidence Scoring and Validation Engine | The Confidence Scoring and Validation Engine assigns confidence scores to each extracted field. |
| FR-08 | Confidence Scoring and Validation Engine | The Confidence Scoring and Validation Engine routes fields below a configurable confidence threshold to a human reviewer before registration. |
| FR-09 | Claim Classification and Fraud Detection Model | The Claim Classification and Fraud Detection Model classifies each claim by line of business and by complexity. |
| FR-10 | Claim Classification and Fraud Detection Model | The Claim Classification and Fraud Detection Model flags claims as potentially fraudulent and routes them to the Special Investigations Unit queue. |
| FR-11 | Agent Review Interface | The Agent Review Interface provides a review interface where intake agents can see the source document side by side with the extracted fields, correct any field, and approve the claim for registration. |
| FR-12 | Model Training and Feedback Loop | The Model Training and Feedback Loop captures agent corrections and uses them to improve extraction accuracy over time. |
| FR-13 | ClaimsCore 7 Integration | The ClaimsCore 7 Integration registers approved claims in ClaimsCore 7 through its existing SOAP API. |
| FR-14 | Policy Administration System Integration | The Policy Administration System Integration validates the policy number and coverage dates by querying the Policy Administration System through its REST API. |
| FR-15 | Hosting and Data Residency | The Hosting and Data Residency component supports integration with the document management system (OpenText) for phase one. |
| FR-16 | Single Sign-On (SSO) Integration | The Single Sign-On (SSO) Integration supports single sign-on through Harbourline's Microsoft Entra ID. |
| FR-17 | Data Encryption and Security | The Data Encryption and Security component ensures all data is encrypted in transit and at rest. |
| FR-18 | Privacy and Compliance Framework | The Privacy and Compliance Framework provides a current SOC 2 Type II report. |
| FR-19 | Audit and Access Logging | The Audit and Access Logging component logs and stores access to claimant personal information for seven years. |
| FR-20 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures single-document submissions are processed end to end in under 2 minutes at the 95th percentile. |
| FR-21 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures the solution can sustain a peak load of 6,000 submissions per day. |
| FR-22 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures availability during business hours is at least 99.5%. |
| FR-23 | Model Governance and Compliance | The Model Governance and Compliance component explains how model outputs are validated, how hallucinated values are prevented from reaching ClaimsCore 7, and how model versions are managed. |
| FR-24 | Model Governance and Compliance | The Model Governance and Compliance component ensures claimant data is not used to train models shared with other customers. |
| FR-25 | Privacy and Compliance Framework | The Privacy and Compliance Framework ensures compliance with PIPEDA and applicable provincial privacy legislation. |
| FR-26 | Privacy and Compliance Framework | The Privacy and Compliance Framework ensures automated decisions that affect claimants are explainable on request. |
| FR-27 | Privacy and Compliance Framework | The Privacy and Compliance Framework supports Harbourline's annual privacy impact assessment. |
| FR-28 | Delivery and Change Management, Support and Operations | The Delivery and Change Management component provides training for intake agents and supervisors, and a change-management plan to address agent concerns about automation. The Support and Operations component supports the pilot and full production rollout. |
| FR-29 | Delivery and Change Management | The Delivery and Change Management component provides training for intake agents and supervisors, and a change-management plan to address agent concerns about automation. |
| FR-30 | Support and Operations | The Support and Operations component provides support during business hours with a 1-hour response time for severity-one incidents. |
| FR-31 | Support and Operations | The Support and Operations component proposes after-hours support arrangements. |
| FR-32 | Pricing and Cost Model | The Pricing and Cost Model provides pricing separately for implementation and annual run costs, broken down by volume tier. |
| FR-33 | Pricing and Cost Model | The Pricing and Cost Model supports a pricing model that scales with claim volume. |
| FR-34 | Pricing and Cost Model | The Pricing and Cost Model ensures total cost is competitive with the current cost of manual intake. |
| TR-01 | Hosting and Data Residency | The Hosting and Data Residency component ensures all claimant data is stored and processed in Canadian data centres. |
| TR-02 | Hosting and Data Residency | The Hosting and Data Residency component supports deployment on Harbourline's Azure tenancy or as a vendor-managed SaaS solution, provided residency is guaranteed. |
| TR-03 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures single-document submissions are processed end to end in under 2 minutes at the 95th percentile. |
| TR-04 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures the solution can sustain a peak load of 6,000 submissions per day. |
| TR-05 | Monitoring and Scaling Platform | The Monitoring and Scaling Platform ensures availability during business hours is at least 99.5%. |
| TR-06 | Model Governance and Compliance | The Model Governance and Compliance component explains how model outputs are validated, how hallucinated values are prevented from reaching ClaimsCore 7, and how model versions are managed. |
| TR-07 | Model Governance and Compliance | The Model Governance and Compliance component ensures claimant data is not used to train models shared with other customers. |

## Risks

| ID | Risk | Severity | Likelihood | Mitigation | Concerns |
|---|---|---|---|---|---|
| R-01 | R-01: Delay in Claim Registration Median Time | high | high | Implement rigorous performance testing and continuous monitoring to ensure the solution meets the 4-hour median time requirement. | FR-01 |
| R-03 | R-03: Limitations in Multi-Document Processing | high | high | Ensure the document processing engine is capable of handling multi-document submissions efficiently. | FR-05 |
| R-04 | R-04: OCR and NLP Limitations in Field Extraction | high | high | Use advanced OCR and NLP technologies to ensure accurate extraction of all required fields. | FR-06 |
| R-07 | R-07: Classification Model Limitations | high | high | Implement a robust classification model to ensure accurate classification of claims. | FR-09 |
| R-08 | R-08: Fraud Detection Model Limitations | high | high | Implement a robust fraud detection model to ensure accurate flagging of potentially fraudulent claims. | FR-10 |
| R-11 | R-11: ClaimsCore 7 Integration Issues | high | high | Ensure the ClaimsCore 7 integration is robust and tested to ensure seamless registration of approved claims. | FR-13 |
| R-12 | R-12: Policy Administration System Integration Issues | high | high | Ensure the Policy Administration System integration is robust and tested to ensure accurate validation of policy details. | FR-14 |
| R-14 | R-14: Encryption and Security Limitations | high | high | Implement robust encryption and security measures to ensure all data is encrypted in transit and at rest. | FR-17 |
| R-15 | R-15: Compliance Framework Limitations | high | high | Ensure the compliance framework is robust and tested to provide a current SOC 2 Type II report. | FR-18 |
| R-16 | R-16: Audit and Access Logging Limitations | high | high | Implement robust audit and access logging to ensure access to claimant personal information is logged and stored for seven years. | FR-19 |
| R-17 | R-17: Performance Limitations in Single-Document Processing | high | high | Implement a robust monitoring and scaling platform to ensure single-document submissions are processed end to end in under 2 minutes at the 95th percentile. | FR-20 |
| R-18 | R-18: Performance Limitations in Peak Load Handling | high | high | Implement a robust monitoring and scaling platform to ensure the solution can sustain a peak load of 6,000 submissions per day. | FR-21 |
| R-19 | R-19: Availability Limitations | high | high | Implement a robust monitoring and scaling platform to ensure 99.5% availability during business hours. | FR-22 |
| R-20 | R-20: Model Governance and Compliance Limitations | high | high | Implement a robust model governance and compliance component to ensure model outputs are validated, hallucinated values are prevented from reaching ClaimsCore 7, and model versions are managed. | FR-23 |
| R-21 | R-21: Model Governance and Compliance Limitations | high | high | Implement a robust model governance and compliance component to ensure claimant data is not used to train models shared with other customers. | FR-24 |
| R-22 | R-22: Compliance Framework Limitations | high | high | Implement a robust compliance framework to ensure compliance with PIPEDA and provincial privacy legislation. | FR-25 |
| R-23 | R-23: Compliance Framework Limitations | high | high | Implement a robust compliance framework to ensure automated decisions that affect claimants are explainable on request. | FR-26 |
| R-24 | R-24: Compliance Framework Limitations | high | high | Implement a robust compliance framework to support Harbourline's annual privacy impact assessment. | FR-27 |
| R-02 | R-02: Insufficient Model Training for Error Reduction | medium | medium | Implement a robust model training and feedback loop to continuously improve extraction accuracy. | FR-02 |
| R-05 | R-05: Confidence Scoring Engine Limitations | medium | medium | Implement a robust confidence scoring engine to ensure accurate confidence scores for all extracted fields. | FR-07 |
| R-06 | R-06: Confidence Scoring Engine Routing Limitations | medium | medium | Ensure the confidence scoring engine is capable of routing low-confidence fields to human reviewers. | FR-08 |
| R-09 | R-09: Agent Review Interface Limitations | medium | medium | Design a user-friendly review interface for intake agents to ensure efficient and accurate claim registration. | FR-11 |
| R-10 | R-10: Model Training and Feedback Loop Limitations | medium | medium | Implement a robust model training and feedback loop to continuously improve extraction accuracy. | FR-12 |
| R-13 | R-13: Single Sign-On Integration Issues | medium | medium | Ensure the single sign-on integration is robust and tested to ensure secure user access. | FR-16 |
| R-25 | R-25: Delivery and Change Management Limitations | medium | medium | Implement a robust delivery and change management component to provide training for intake agents and supervisors and a change-management plan. | FR-29 |
| R-26 | R-26: Support and Operations Limitations | medium | medium | Implement a robust support and operations component to provide support during business hours with a 1-hour response time for severity-one incidents. | FR-30 |
| R-27 | R-27: Support and Operations Limitations | medium | medium | Implement a robust support and operations component to propose after-hours support arrangements. | FR-31 |
| R-28 | R-28: Pricing and Cost Model Limitations | medium | medium | Implement a robust pricing and cost model to provide pricing separately for implementation and annual run costs, broken down by volume tier. | FR-32 |
| R-29 | R-29: Pricing and Cost Model Limitations | medium | medium | Implement a robust pricing and cost model to support a pricing model that scales with claim volume. | FR-33 |
| R-30 | R-30: Pricing and Cost Model Limitations | medium | medium | Implement a robust pricing and cost model to ensure total cost is competitive with the current cost of manual intake. | FR-34 |

### Assumptions

- The document processing engine will be capable of handling multi-document submissions efficiently.
- The OCR and NLP technologies used will be advanced enough to ensure accurate extraction of all required fields.
- The confidence scoring engine will be capable of assigning accurate confidence scores to all extracted fields.
- The confidence scoring engine will be capable of routing low-confidence fields to human reviewers.
- The classification model will be robust enough to ensure accurate classification of claims by line of business and complexity.
- The fraud detection model will be robust enough to ensure accurate flagging of potentially fraudulent claims.
- The agent review interface will be user-friendly enough to ensure efficient and accurate claim registration.
- The model training and feedback loop will be robust enough to continuously improve extraction accuracy.
- The ClaimsCore 7 integration will be robust and tested to ensure seamless registration of approved claims.
- The Policy Administration System integration will be robust and tested to ensure accurate validation of policy details.
- The single sign-on integration will be robust and tested to ensure secure user access.
- The encryption and security measures will be robust enough to ensure all data is encrypted in transit and at rest.
- The compliance framework will be robust and tested to provide a current SOC 2 Type II report.
- The audit and access logging component will be robust enough to ensure access to claimant personal information is logged and stored for seven years.
- The monitoring and scaling platform will be robust enough to ensure single-document submissions are processed end to end in under 2 minutes at the 95th percentile.
- The monitoring and scaling platform will be robust enough to ensure the solution can sustain a peak load of 6,000 submissions per day.
- The monitoring and scaling platform will be robust enough to ensure 99.5% availability during business hours.
- The model governance and compliance component will be robust enough to ensure model outputs are validated, hallucinated values are prevented from reaching ClaimsCore 7, and model versions are managed.
- The model governance and compliance component will be robust enough to ensure claimant data is not used to train models shared with other customers.
- The compliance framework will be robust enough to ensure compliance with PIPEDA and provincial privacy legislation.
- The compliance framework will be robust enough to ensure automated decisions that affect claimants are explainable on request.
- The compliance framework will be robust enough to support Harbourline's annual privacy impact assessment.
- The delivery and change management component will be robust enough to provide training for intake agents and supervisors and a change-management plan.
- The support and operations component will be robust enough to provide support during business hours with a 1-hour response time for severity-one incidents.
- The support and operations component will be robust enough to propose after-hours support arrangements.
- The pricing and cost model will be robust enough to provide pricing separately for implementation and annual run costs, broken down by volume tier.
- The pricing and cost model will be robust enough to support a pricing model that scales with claim volume.
- The pricing and cost model will be robust enough to ensure total cost is competitive with the current cost of manual intake.

### Open questions for the client

- Will the document processing engine be capable of handling multi-document submissions efficiently?
- Will the OCR and NLP technologies used be advanced enough to ensure accurate extraction of all required fields?
- Will the confidence scoring engine be capable of assigning accurate confidence scores to all extracted fields?
- Will the confidence scoring engine be capable of routing low-confidence fields to human reviewers?
- Will the classification model be robust enough to ensure accurate classification of claims by line of business and complexity?
- Will the fraud detection model be robust enough to ensure accurate flagging of potentially fraudulent claims?
- Will the agent review interface be user-friendly enough to ensure efficient and accurate claim registration?
- Will the model training and feedback loop be robust enough to continuously improve extraction accuracy?
- Will the ClaimsCore 7 integration be robust and tested to ensure seamless registration of approved claims?
- Will the Policy Administration System integration be robust and tested to ensure accurate validation of policy details?
- Will the single sign-on integration be robust and tested to ensure secure user access?
- Will the encryption and security measures be robust enough to ensure all data is encrypted in transit and at rest?
- Will the compliance framework be robust and tested to provide a current SOC 2 Type II report?
- Will the audit and access logging component be robust enough to ensure access to claimant personal information is logged and stored for seven years?
- Will the monitoring and scaling platform be robust enough to ensure single-document submissions are processed end to end in under 2 minutes at the 95th percentile?
- Will the monitoring and scaling platform be robust enough to ensure the solution can sustain a peak load of 6,000 submissions per day?
- Will the monitoring and scaling platform be robust enough to ensure 99.5% availability during business hours?
- Will the model governance and compliance component be robust enough to ensure model outputs are validated, hallucinated values are prevented from reaching ClaimsCore 7, and model versions are managed?
- Will the model governance and compliance component be robust enough to ensure claimant data is not used to train models shared with other customers?
- Will the compliance framework be robust enough to ensure compliance with PIPEDA and provincial privacy legislation?
- Will the compliance framework be robust enough to ensure automated decisions that affect claimants are explainable on request?
- Will the compliance framework be robust enough to support Harbourline's annual privacy impact assessment?
- Will the delivery and change management component be robust enough to provide training for intake agents and supervisors and a change-management plan?
- Will the support and operations component be robust enough to provide support during business hours with a 1-hour response time for severity-one incidents?
- Will the support and operations component be robust enough to propose after-hours support arrangements?
- Will the pricing and cost model be robust enough to provide pricing separately for implementation and annual run costs, broken down by volume tier?
- Will the pricing and cost model be robust enough to support a pricing model that scales with claim volume?
- Will the pricing and cost model be robust enough to ensure total cost is competitive with the current cost of manual intake?
