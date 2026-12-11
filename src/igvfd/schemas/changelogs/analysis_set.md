## Changelog for *`analysis_set.json`*

### Minor changes since schema version 8

* Add `annotation_type`.
* Add calculated property `annotation_category`.
* Add `cell_type`.
* Add `de_comparison_class`, `de_contrast`, `de_trait`, `de_trait_description`, and `de_method` for differential expression analysis sets.
* Add `demographic` to the `de_comparison_class` enum for age and sex analyses; `clinical_trait` now covers BMI, HbA1c and C-peptide.
* Add `cell_cell_communication` to the `annotation_type` enum for cell-cell communication analysis results (e.g. LIANA+); it maps to the `Cell-cell communication` annotation category.
* Add `cell_states` to the `annotation_type` enum for cell states and gene programs; it maps to the new `Cell states` annotation category.
* Add `gene_programs` to the `annotation_type` enum for gene program loadings and annotations; it maps to the new `Gene programs` annotation category. `cell_states` now covers cell states only.

### Schema version 7

* Adjust `file_set_type` enum list to replace `primary analysis` with `principal analysis`.

### Minor changes since schema version 6

* Extend `collections` enum list to include `Vista`.
* Extend `collections` enum list to include `IGVF_catalog_beta_v0.2`.
* Extend `collections` enum list to include `IGVF_catalog_beta_v0.3`.
* Extend `collections` enum list to include `IGVF_catalog_beta_v0.4`.
* Add calculated property `input_file_set_for`.

### Schema version 6

* Require `release_timestamp` for any objects with `released`, `archived`, or `revoked` status.

### Minor changes since schema version 5

* Update `aliases` regex to add `buenrostro-bernstein` as a namespace.
* Add `release_timestamp`.
* Add `MPRAbase` to `collections`.
* Add calculated `submitted_files_timestamp`.

### Schema version 5

* Disallow empty strings in `description`.

### Schema version 4

* Add `file_set_type`.
* Require `file_set_type`.

### Minor changes since schema version 3

* Add `files`.
* Add `dbxrefs`.
* Add `control_for`.
* Add `publication_identifiers`.
* Convert `donors` to be calculated from `samples`.
* Expand `collections` enum list to include `ClinGen`, `GREGoR`, `IGVF_catalog_beta_v0.1`, and `MaveDB`.
* Rename `assay_title` to `assay_titles`.

### Schema version 3

* Change `accessionType` to `DS`

### Schema version 2

* Rename `sample` to `samples`.
* Rename `donor` to `donors`.
* Rename `input_file_set` to `input_file_sets`.
