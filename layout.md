## Redesign the Streamlit order creation interface

Act as an experienced UI/UX designer and Python developer specialising in elegant, minimal interfaces for boutique design and lifestyle brands.

Review the existing Streamlit application and redesign its visual appearance, layout and user experience without compromising the underlying functionality.

### 1. Design direction

The application supports a small business producing personalised, 3D-printed wedding and event accessories. Its appearance should reflect craftsmanship, elegance, simplicity and attention to detail.

Move away from the recognisable default Streamlit aesthetic towards something resembling a contemporary boutique design studio.

Use the existing brand palette where available. Otherwise, use the following as a starting point:

- Warm ivory — `#F8F6F1` — main background
- Soft cream — `#EDE8DF` — secondary surfaces
- Muted sage — `#8B9B83` — primary accent
- Terracotta — `#B77D65` — secondary accent
- Warm charcoal — `#343630` — typography
- Sand — `#D9D0C2` — borders and dividers

Use elegant serif typography for headings and clean sans-serif typography for controls and body text. Incorporate generous whitespace, subtle borders, restrained rounded corners and a consistent visual hierarchy.

Avoid excessive shadows, saturated colours, unnecessary icons, gradients and anything resembling a corporate analytics dashboard.

### 2. Order creation experience

Organise the interface around the natural production workflow:

1. **Select product** — choose from available models and design variations.
2. **Personalise** — configure fonts, dimensions, colours and product-specific parameters.
3. **Add names** — enter individual names or upload a bulk CSV.
4. **Review** — inspect previews, dimensions and quality checks.
5. **Generate** — export production-ready files.

Where screen space permits, use a two-column layout with configuration controls on the left and a prominent product preview on the right.

Make the experience intuitive without requiring knowledge of Python, OpenSCAD or the underlying production engine.

### 3. Reusable design components

Establish a consistent design system covering:

- Product selection cards.
- Colour swatches.
- Typography and spacing.
- Input fields and upload areas.
- Primary and secondary buttons.
- Product previews.
- Validation messages and quality indicators.
- Order summaries.

Use visual selection controls instead of dropdown menus where they genuinely improve usability.

### 4. Technical requirements

Keep Streamlit and Python as the underlying framework. Do not introduce a separate frontend framework or unnecessary dependencies.

Separate styling and reusable UI components from business logic. Centralise design tokens so that colours, typography and spacing can be updated easily across the entire application.

Ensure the interface dynamically accommodates new product models and their respective parameters without requiring a redesign each time a product is introduced.

Preserve all existing functionality, including geometry generation, dimensional validation, quality checks, bulk order processing and file exports.

Prioritise native Streamlit theming and supported components. Use custom CSS selectively, avoiding fragile dependencies on Streamlit's internal HTML structure.

### 5. Implementation

Inspect the existing repository before making changes. Reuse its architecture wherever appropriate and avoid unnecessary refactoring.

Implement the redesign directly, test the complete order creation workflow and document the styling decisions and any structural changes.

The final result should feel like a purpose-built, professional order management and product personalisation application, not a generic Streamlit prototype.