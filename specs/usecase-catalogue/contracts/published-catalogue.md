# Published catalogue seam

Provider: root-site ORG-CATALOGUE-R015
Consumer: arbora ARBORA-FLEET-R099.1


## Wire shape

- The build writes `catalogue/usecases.v2.json`, `catalogue/usecases.v2.schema.json` and `catalogue/digests.json` beside the page.
- The document has the schema `usecase-catalogue/2`; each case carries its availability as one of `planned`, `next_release` or `works_today`.
- `digests.json` holds the SHA-256 of the document and of the schema, so a reader pins the publication by digest.

## Refusal codes

- A document that does not validate against its own schema fails the build with `CATALOGUE_INVALID`.
- A reader whose pinned digest differs from the published one refuses the catalogue.

## Owner rows

- ORG-CATALOGUE-R015 writes the three files.
- ORG-CATALOGUE-R017 fixes the availability values the document may hold.

## Authoritative types

- The document schema is `usecase-catalogue/2`; its authority is `SCHEMA` in `use-cases/tools/catalogue.py`.
- Availability is the closed set `planned`, `next_release`, `works_today` (ORG-CATALOGUE-R017).

## Test vectors

- `use-cases/tests/test_build.py::test_the_build_publishes_one_versioned_catalogue` builds the fixture and validates the document against its schema.
- `use-cases/tests/test_verify.py::test_the_meet_of_every_pair_of_availabilities_is_the_weaker` fixes the availability values.
