import torch
from transformers import AutoProcessor, MusicgenForConditionalGeneration
from diffusers import AutoPipelineForText2Image

print("Downloading MusicGen-small...")
processor = AutoProcessor.from_pretrained("facebook/musicgen-small")
model = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small")
print("MusicGen downloaded!")

print("Downloading Dreamshaper-8 (SD 1.5)...")
pipeline = AutoPipelineForText2Image.from_pretrained(
    "Lykon/dreamshaper-8",
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    use_safetensors=True
)
print("Dreamshaper downloaded!")
print("All models successfully pre-loaded!")
