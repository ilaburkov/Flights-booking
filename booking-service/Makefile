generate:
	mkdir -p app/generated
	datamodel-codegen \
		--input openapi/booking.yaml \
		--output app/generated/models.py \
		--output-model-type pydantic_v2.BaseModel \
		--input-file-type openapi \
		--use-standard-collections \
		--target-python-version 3.12 \
		--field-constraints \
		--use-annotated

run: generate
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
