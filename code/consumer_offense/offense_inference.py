import torch
import numpy as np
from transformers import BertForSequenceClassification, BertTokenizer


def load_model(model_path: str) -> BertForSequenceClassification:
    """Load the offense detection model from a checkpoint file."""
    model = BertForSequenceClassification.from_pretrained('bert-base-uncased', num_labels=2)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    checkpoint = torch.load(model_path, map_location=device, weights_only=False)
    # strict=False: old checkpoints include position_ids as a persistent buffer
    # that newer transformers dropped — safe to skip.
    model.load_state_dict(checkpoint['state_dict'], strict=False)
    model.eval()

    return model


def predict(model: BertForSequenceClassification, text: str) -> int:
    """Return 1 if text is offensive, 0 otherwise."""
    tokenizer = BertTokenizer.from_pretrained('bert-base-uncased')

    inputs = tokenizer.encode_plus(
        text,
        add_special_tokens=True,
        return_attention_mask=True,
        return_token_type_ids=True,
        padding='max_length',
        max_length=64,
        truncation=True,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    input_ids = torch.tensor(inputs['input_ids']).unsqueeze(0).to(device)
    attention_mask = torch.tensor(inputs['attention_mask']).unsqueeze(0).to(device)
    token_type_ids = torch.tensor(inputs['token_type_ids']).unsqueeze(0).to(device)

    with torch.no_grad():
        outputs = model(input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
        predictions = np.argmax(outputs[0].detach().cpu().numpy(), axis=1)

    return int(predictions[0])
