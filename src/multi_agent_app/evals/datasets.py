from langsmith import Client


def ensure_dataset(client: Client, dataset_name: str, examples: list[dict], input_key: str, output_key: str):
    if client.has_dataset(dataset_name=dataset_name):
        return

    dataset = client.create_dataset(dataset_name=dataset_name)
    client.create_examples(
        inputs=[{input_key: ex[input_key]} for ex in examples],
        outputs=[{output_key: ex[output_key]} for ex in examples],
        dataset_id=dataset.id,
    )
