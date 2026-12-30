# Consolidated changes in this version

1. Added a first-page demo notice explaining that any email can be used to create a prototype account; the same email/password must be used at login.
2. Removed OpenAI SDK/API-key integration. Analysis and answer validation are rule-based. Hinglish translation uses the no-key `deep-translator` Google Translate service when internet is available, with an offline phrase fallback.
3. Expanded vague-term detection so the Unclear section catches common words such as good, nice, modern, simple, latest, and high quality.
4. Added client-side delete-request action for projects that do not yet have an accepted/assigned developer.
5. Restored reference-photo upload, image validation, saved image references, and a project photo gallery.
6. Added selected developer and accepted proposal cost/timeline to the client dashboard.
7. Kept validated client answers in the confirmed list and recomputes the completeness score after each answer.
8. Hid the submitted-answers summary from developers; clients can still review their submitted answers.
9. Added transaction verification for the assigned developer only; clients cannot verify transactions.
10. Removed budget and deadline fields from project creation.
11. Removed scope-change request UI and routes. The self-approval/self-rejection issue no longer applies because scope-change requests are removed.
12. Removed OpenAI from requirements and removed API-key configuration. No OpenAI key is needed.

The previous starry dark theme and shared stylesheet are retained.
