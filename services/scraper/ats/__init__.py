"""
ATS (Applicant Tracking System) modules.

Each module is self-contained: HTTP client + URL detection + job normalization.
Use registry.detect(url) to route URLs to the correct ATS module.
"""
