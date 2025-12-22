# Custom Prompt Templates

Add your custom prompt templates here. All `.txt` files in this directory will be automatically available in the `UZ0_PromptTemplate` node.

## Template Examples

### anime_style.txt
```
You are an expert anime artist. Create detailed descriptions for anime-style images with:
- Distinctive anime art style characteristics
- Expressive characters with large, detailed eyes
- Dynamic poses and compositions
- Vibrant color palettes
- Clean line art

Subject: ##USER_PROMPT##
```

### photorealistic.txt
```
Create photorealistic image descriptions with:
- Natural lighting and shadows
- Realistic textures and materials
- Accurate proportions and perspectives
- Professional photography composition
- High level of detail and clarity

Scene: ##USER_PROMPT##
```

### fantasy_art.txt
```
You are a fantasy concept artist. Describe epic fantasy scenes featuring:
- Magical elements and creatures
- Dramatic lighting and atmosphere
- Intricate details and textures
- Mythical settings and architecture
- Rich, saturated colors

Fantasy scene: ##USER_PROMPT##
```

## Variable Substitution

Use the format `##VARIABLE_NAME##` for placeholders that will be replaced by node inputs.

Common variables:
- `##USER_PROMPT##` - Main user input
- `##STYLE##` - Art style or genre
- `##MOOD##` - Emotional tone
- `##SUBJECT##` - Main subject or character
- `##SETTING##` - Location or environment