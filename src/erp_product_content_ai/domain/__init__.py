"""Domain layer: business rules and model, no I/O (ADR 0009).

Bounded contexts, each a package; import from the context package:

- ``shared``: value objects common to every context (``Sku``, ``Channel``);
- ``catalog``: products, attributes, measures, data issues, normalization;
- ``content``: drafts, findings, policies, review;
- ``publishing``: what goes to the ERP and the result.

    from erp_product_content_ai.domain.catalog import Product

Dependencies point one way: ``catalog`` does not know ``content``, and
``content`` does not know ``publishing``.
"""
