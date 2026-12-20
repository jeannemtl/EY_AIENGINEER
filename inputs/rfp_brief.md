# Request for Proposal: Intelligent Claims Intake Platform

Issued by: Harbourline Mutual Insurance (fictional organisation, synthetic RFP for evaluation purposes)
Reference: HMI-RFP-2026-014
Response deadline: 30 January 2027

## 1. Background

### 1.1 About Harbourline Mutual
Harbourline Mutual is a regional property and casualty insurer serving approximately 1.2 million policyholders across three provinces. Claims are currently received by email, web form, fax and post, and are keyed into the legacy claims system (ClaimsCore 7) by a team of 85 intake agents.

### 1.2 Problem statement
Average time from first notice of loss to claim registration is 3.4 business days. Roughly 18% of claims are registered with missing or incorrect data, which causes rework downstream. Intake volume peaks at four times the daily average after severe weather events, and the intake team cannot scale to absorb those peaks.

## 2. Objectives

### 2.1 Business objectives
The platform must reduce the median time from first notice of loss to claim registration to under 4 business hours. The platform should reduce data-entry errors at registration by at least 50% within six months of go-live. Intake agents should be redeployed to complex claims rather than replaced.

### 2.2 Success measures
The vendor shall propose measurable KPIs for accuracy, throughput and agent adoption, together with the method used to measure each KPI before and after go-live.

## 3. Scope of work

### 3.1 Document ingestion
The solution must accept claim submissions from email, the customer web portal, scanned fax and scanned post. Supported formats must include PDF, JPEG, PNG, TIFF and Microsoft Word. The solution must handle multi-document submissions in which a single claim includes several attachments.

### 3.2 Information extraction
The solution must extract policy number, claimant name, date of loss, loss location, loss type and estimated amount from each submission. Each extracted field must carry a confidence score. Fields below a configurable confidence threshold must be routed to a human reviewer before registration.

### 3.3 Classification and triage
The solution must classify each claim by line of business (home, auto, commercial property) and by complexity. Claims flagged as potentially fraudulent by the classification model must be routed to the Special Investigations Unit queue and must never be auto-registered.

### 3.4 Human review workstation
The solution must provide a review interface in which intake agents can see the source document side by side with the extracted fields, correct any field, and approve the claim for registration. Agent corrections should be captured and used to improve extraction accuracy over time.

### 3.5 Integration
The solution must register approved claims in ClaimsCore 7 through its existing SOAP API. The solution must look up policy details from the Policy Administration System through its REST API to validate the policy number and coverage dates. Integration with the document management system (OpenText) is desirable but not mandatory for phase one.

## 4. Technical requirements

### 4.1 Hosting and data residency
All claimant data must be stored and processed in Canadian data centres. The solution may be deployed on Harbourline's Azure tenancy or as a vendor-managed SaaS, provided residency is guaranteed.

### 4.2 Security
The solution must support single sign-on through Harbourline's Microsoft Entra ID. All data must be encrypted in transit and at rest. The vendor must provide a current SOC 2 Type II report. Access to claimant personal information must be logged and auditable for seven years.

### 4.3 Performance and availability
The solution must process a single-document submission end to end in under 2 minutes at the 95th percentile. The solution must sustain a peak load of 6,000 submissions per day. Availability during business hours must be at least 99.5%.

### 4.4 Use of AI models
Where large language models or other machine-learning models are used, the vendor must explain how model outputs are validated, how hallucinated or fabricated values are prevented from reaching ClaimsCore 7, and how model versions are managed. Claimant data must not be used to train models shared with other customers.

## 5. Regulatory and compliance
The solution must comply with PIPEDA and applicable provincial privacy legislation. Automated decisions that affect claimants must be explainable on request. The vendor must support Harbourline's annual privacy impact assessment.

## 6. Implementation and support

### 6.1 Timeline
Harbourline expects a pilot on home claims within 12 weeks of contract signature and full production across all lines of business within 9 months. The pilot must run in parallel with the current manual process.

### 6.2 Training and change management
The vendor shall provide training for intake agents and supervisors, and a change-management plan that addresses agent concerns about automation.

### 6.3 Support
The vendor must provide support during business hours (8:00 to 20:00 Eastern) with a 1-hour response time for severity-one incidents. After-hours support arrangements are to be proposed by the vendor.

## 7. Commercial terms
Pricing must be presented separately for implementation and for annual run costs, broken down by volume tier. Harbourline prefers a pricing model that scales with claim volume. Total cost should be competitive with the current cost of manual intake, which is estimated at CAD 4.1 million per year.

## 8. Proposal format
Responses should not exceed 40 pages excluding appendices, and must include a solution architecture, an implementation plan, a risk register, three client references in insurance, and named key personnel with CVs.
