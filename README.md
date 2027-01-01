HiddenWater starter code. Follow the HiddenWater Instruction Book.

Practice run (no account needed):
    pip install -r requirements.txt
    python tests/make_fake_data.py
    python pipeline/s2_extract.py data/fake_A.h5 data/fake_B.h5
    python pipeline/s3_classify.py
    python pipeline/s4_mosaic.py
    python pipeline/s5_tiles.py
    python -m http.server 8000 -d docs
