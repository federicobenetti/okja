## Objective

Refactor the existing repository to support a growing catalogue of parametric OpenSCAD models while keeping the Python engine and Streamlit application simple, modular and scalable.

The goal is to introduce new products, designs and customisation options without having to rewrite the application or duplicate existing functionality.

## 1. Repository structure

Review the existing repository and organise it around the following suggested structure, adapting it where appropriate:

```text
repo/
├── app.py
├── engine/
│   ├── generator.py
│   ├── measurement.py
│   ├── validation.py
│   └── export.py
├── models/
│   ├── products/
│   │   ├── nameplace.scad
│   │   ├── namecutout.scad
│   │   └── keyring.scad
│   ├── components/
│   │   ├── bases.scad
│   │   ├── lettering.scad
│   │   └── geometry.scad
│   └── assets/
│       ├── fonts/
│       └── shapes/
├── config/
│   └── products.json
├── tests/
├── requirements.txt
└── README.md
```

Separate the finished product models from reusable geometric components, configuration and Python production logic.

## 2. Product configuration

Introduce a central product registry that defines the available models and their customisation options, including:

- Product name and description.
- Associated OpenSCAD file.
- Available parameters, default values and permitted ranges.
- Compatible fonts, base shapes and design options.
- Product-specific dimensional constraints.
- Applicable quality checks.

Adding a new product should primarily require creating an OpenSCAD file and registering it in the configuration, rather than modifying the Streamlit application or Python engine.

## 3. OpenSCAD modelling standards

Maintain a consistent interface across models wherever possible, preserving existing conventions such as:

- `name`
- `font`
- `font_size`
- `text_scale`
- `text_center`
- `mode`

Preserve the distinction between measurement and model generation modes for personalised lettering.

Extract common geometry into reusable components. For example, multiple products should be able to use the same lettering, base shapes and decorative elements without duplicating their implementation.

Allow products to define additional parameters when necessary. Do not force fundamentally different products into an unnecessarily rigid interface.

## 4. Streamlit application

Make the application product-driven rather than hardcoded around a single model.

The ideal user workflow is:

1. Select a product.
2. Select its design and available customisation options.
3. Enter individual names or upload a CSV for batch production.
4. Preview the configuration and review quality checks.
5. Resolve any validation issues.
6. Generate and download the production files.

The interface should dynamically display only the parameters relevant to the selected product, using the product registry as its source of truth.

Preserve a consistent user experience when switching between products. Avoid exposing irrelevant technical parameters to the user.

## 5. Quality checks

Preserve all existing quality checks and centralise them wherever practical.

Distinguish between:

**Universal checks**
- Valid input and parameter values.
- Successful OpenSCAD rendering.
- Valid, non-empty geometry.
- Watertight meshes.
- Compatibility with printer build dimensions.

**Product-specific checks**
- Text fitting and minimum lettering size.
- Connected lettering for standalone name models.
- Minimum wall and feature thickness.
- Attachment dimensions and structural constraints.
- Expected number of connected components.

Quality checks should be automatically applied based on the selected product. Clearly distinguish blocking errors from warnings that require manual review.

Do not present geometrical validation as a guarantee of physical printability.

## 6. Scalability and maintainability

Design the architecture around the principle that adding a new product should require minimal changes to the existing system.

The benefits should include:

- Faster development of new products.
- Consistent quality standards across the catalogue.
- Reusable designs and geometric components.
- Easier maintenance and testing.
- Reduced manual intervention during batch production.
- A consistent Streamlit experience as the catalogue grows.

## Implementation approach

Before implementing changes, review the current repository and identify which existing functionality can be reused.

Prioritise simplicity, backward compatibility and maintainability. Avoid unnecessary abstractions, additional dependencies or overengineering.

Use the existing nameplace model as the reference implementation, then demonstrate that a second model can be introduced through the proposed architecture without duplicating the production workflow.

Update the README with clear instructions explaining how to add a new product, introduce a new design variation and configure its quality checks.