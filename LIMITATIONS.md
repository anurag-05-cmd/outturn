# Limits and interpretation

- The source describes Olist marketplace orders in 2016–2018. It lacks processor statements, payment dates, fees, refunds and policy decisions. Equality is arithmetic agreement. A mismatch can reflect an unobserved business rule. A missing group might reflect the order lifecycle.
- Import is deliberately scoped to the verified Olist release. Arbitrary merchant CSVs, multi-currency conversion, corrections to raw records and settlement matching are outside scope.
- The experiment assumes payments already grouped by order. It withholds a cross-table association. It cannot infer which individual payments to group without an identifier. Different query orders can propose the same candidate. There is no global assignment.
- Only monetary evidence is shared. Identical amounts are commonplace. Candidate pool size, tie ordering and selection pressure affect results. Top-k metrics include arbitrary tie breaks. Validation precision does not guarantee safe individual decisions. No model makes operational changes.
- Isolation scores are descriptive and sensitive to random seed and threshold. The robust driver is a separate indicator. No fraud detection accuracy is claimed.
- The eight-document library is curated offline. Its small query set does not represent user traffic. Published processor guidance may change and is not merchant policy. Gemini is optional and extractive. No live provider evaluation has been performed.
- The local database retains execution history, the latest trained experiment and review events. Changing training code requires explicit retraining. A rule or data migration needs a separate store. The application is for local study and evaluation. No production compliance assessment has been performed.
