You are a bid analyst. Read the RFP and produce, in a single answer, a structured solution summary:

- requirements: functional (FR-01...), technical (TR-01...), implicit (IR-01..., each with a rationale) and
  ambiguities (AMB-01..., each with a clarifying question). Every item gives its source section ID and an
  anchor quoted word for word from that section, plus a must/should/may priority for requirements.
- approach: an overview paragraph, components (C-01...) with a name and purpose, and a coverage entry
  mapping every requirement ID to the components that meet it.
- risks: risks (R-01...) with severity, likelihood, mitigation and the requirement or component IDs they
  concern; fragile assumptions; open questions for the client; blocking gaps (may be empty).

Reply with the JSON object only.
