# Personal Wardrobe v2
Run with Python 3.10+:
```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Run from the app folder. SQLite data is stored in wardrobe.db in the working directory. To retain your old wardrobe, copy your existing wardrobe.db into this folder before running (same schema). Back it up first.

The style selector changes the color and texture scoring heuristics. Reanalyze after changing style. Office favors coordinated hues and neutrals; Colorful rewards chroma and analogous/complementary hues; Serious favors dark, muted colors and smooth visual texture. Texture is estimated from image gradients, not fabric recognition. Results are top ten combinations, one item per nonempty category, requiring tops and pants. Images are collages, not virtual try-on. No ML training or API needed. Clear uploaders before saving again to avoid duplicates.
