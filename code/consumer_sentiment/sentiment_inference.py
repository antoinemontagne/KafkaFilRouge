
from transformers import BertModel, BertTokenizer, BertConfig
import torch
import torch.nn as nn


class SentimentClassifier(torch.nn.Module):
    """BERT-based classifier returning one of three sentiment classes."""

    def __init__(self, n_classes: int) -> None:
        super().__init__()
        self.bert = BertModel.from_pretrained('bert-base-cased')
        self.drop = nn.Dropout(p=0.3)
        self.out = nn.Linear(self.bert.config.hidden_size, n_classes)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor, return_dict: bool = False) -> torch.Tensor:
        _, pooled_output = self.bert(
            input_ids=input_ids,
            attention_mask=attention_mask,
            return_dict=return_dict,
        )
        output = self.drop(pooled_output)
        return self.out(output)


def load_model(model_path: str, verbose: bool = True) -> SentimentClassifier:
    """Load the sentiment model from a legacy pickle, rebuilding with current transformers."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # Load the legacy pickle only to extract the state dict, then discard it.
    # The embedded BertModel/BertConfig objects are incompatible with the
    # installed transformers version — rebuilding avoids attribute-mismatch errors.
    legacy = torch.load(model_path, map_location="cpu", weights_only=False)
    state_dict = legacy.state_dict()
    n_classes = state_dict["out.bias"].shape[0]
    del legacy

    # BertModel(config) skips the pretrained weight download; real weights come from state_dict.
    config = BertConfig.from_pretrained("bert-base-cased")
    model = SentimentClassifier.__new__(SentimentClassifier)
    nn.Module.__init__(model)
    model.bert = BertModel(config)
    model.drop = nn.Dropout(p=0.3)
    model.out = nn.Linear(config.hidden_size, n_classes)

    # strict=False: old checkpoints may include position_ids as a persistent buffer
    model.load_state_dict(state_dict, strict=False)
    model.to(device)
    model.eval()

    if verbose:
        print("Ternary sentiment model has been loaded correctly")
    return model


def predict(model: SentimentClassifier, text: str) -> int:
    """Return the predicted sentiment class index for text."""
    tokenizer = BertTokenizer.from_pretrained('bert-base-cased')
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    encoded_review = tokenizer.encode_plus(
        text,
        max_length=160,
        add_special_tokens=True,
        return_token_type_ids=False,
        padding='max_length',
        return_attention_mask=True,
        truncation=True,
        return_tensors='pt',
    )

    input_ids = encoded_review['input_ids'].to(device)
    attention_mask = encoded_review['attention_mask'].to(device)

    with torch.no_grad():
        output = model(input_ids, attention_mask)
        _, prediction = torch.max(output, dim=1)

    return prediction.item()
