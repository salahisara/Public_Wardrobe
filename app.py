import streamlit as st
import sqlite3, io, itertools, heapq
from PIL import Image, ImageOps, ImageDraw
import numpy as np

st.set_page_config(page_title='My Wardrobe', page_icon='👗', layout='wide')
CATEGORIES = ['Tops', 'Pants', 'Scarves', 'Coats', 'Accessories']
DB = 'wardrobe.db'

def connect():
    con = sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS clothes (id INTEGER PRIMARY KEY, category TEXT, name TEXT, image BLOB, r REAL, g REAL, b REAL, texture REAL)')
    return con

def analyze_image(data):
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
    im.thumbnail((1200, 1200))
    buf = io.BytesIO(); im.save(buf, format='JPEG', quality=90)
    a = np.asarray(im.resize((128, 128)), dtype=float)
    # Ignore near-white background when possible; assumes a light, plain backdrop.
    mask = np.min(a, axis=2) < 235
    pixels = a[mask] if mask.sum() > 100 else a.reshape(-1, 3)
    rgb = np.median(pixels, axis=0)
    gray = a @ np.array([0.299, 0.587, 0.114])
    dx = np.abs(np.diff(gray, axis=1)); dy = np.abs(np.diff(gray, axis=0))
    mx = mask[:, 1:] & mask[:, :-1]; my = mask[1:, :] & mask[:-1, :]
    gradients = np.concatenate([dx[mx], dy[my]])
    texture = float(gradients.mean() / 255) if gradients.size else 0.0
    return buf.getvalue(), rgb, texture

def lab(rgb):
    x = np.asarray(rgb, dtype=float) / 255
    x = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
    xyz = np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.0721750],[.0193339,.1191920,.9503041]]) @ x
    v = xyz / np.array([.95047,1.,1.08883]); d = 6/29
    f = np.where(v > d**3, np.cbrt(v), v/(3*d*d)+4/29)
    return np.array([116*f[1]-16, 500*(f[0]-f[1]), 200*(f[1]-f[2])])

STYLES = ['Office', 'Colorful', 'Serious']

def color_score(a,b,style):
    a,b=lab(a),lab(b)
    ca,cb=np.linalg.norm(a[1:]),np.linalg.norm(b[1:])
    if style=='Serious':
        return float(np.clip(1-(ca+cb)/180-(a[0]+b[0])/400,0,1))
    if min(ca,cb)<15:
        return .92 if style=='Office' else .78
    cosine=float(np.clip(np.dot(a[1:],b[1:])/(ca*cb),-1,1))
    if style=='Colorful': return float(.55+.45*abs(cosine))
    return float(.45+.55*(cosine+1)/2)

def score(items,style):
    pairs=list(itertools.combinations(items,2))
    c=float(np.mean([color_score(a['rgb'],b['rgb'],style) for a,b in pairs])) if pairs else 1.
    t=float(np.mean([max(0.,1-abs(a['texture']-b['texture'])/.18) for a,b in pairs])) if pairs else 1.
    if style=='Serious':
        smooth=float(np.mean([max(0.,1-i['texture']/.12) for i in items]))
        t=.6*t+.4*smooth
    elif style=='Colorful':
        chroma=float(np.mean([min(1.,np.linalg.norm(lab(i['rgb'])[1:])/45) for i in items]))
        c=.75*c+.25*chroma
    return .7*c+.3*t,c,t

def collage(items):
    # A flat-lay contact sheet, not a generated image of a person wearing the outfit.
    w,h=300,340
    cols=min(3,len(items)); rows=(len(items)+cols-1)//cols
    out=Image.new('RGB',(cols*w,rows*h),'white'); draw=ImageDraw.Draw(out)
    for i,item in enumerate(items):
        im=Image.open(io.BytesIO(item['image'])).convert('RGB'); im.thumbnail((w-16,h-35))
        x=(i%cols)*w; y=(i//cols)*h
        out.paste(im,(x+(w-im.width)//2,y+(h-30-im.height)//2))
        draw.text((x+10,y+h-24),item['category'],fill='black')
    return out

def load_items():
    with connect() as con:
        rows=con.execute('SELECT id,category,name,image,r,g,b,texture FROM clothes ORDER BY id').fetchall()
    return [dict(id=r[0],category=r[1],name=r[2],image=r[3],rgb=r[4:7],texture=r[7]) for r in rows]

# Warm editorial palette inspired by the supplied references.
st.markdown('''<style>
.stApp {background:#eee7da; color:#332b29;}
[data-testid="stHeader"] {background:#eee7da;}
.block-container {padding-top:2rem; max-width:1400px;}
.editorial {font-family:Georgia,'Times New Roman',serif; color:#f45b0b; text-align:center; font-weight:700; letter-spacing:-.055em; line-height:1.04; text-shadow:3px 3px #a5a9c1; margin:0.3em 0;}
.hero {font-size:clamp(48px,8vw,112px);}
.section {font-size:clamp(32px,4.5vw,68px); text-shadow:none;}
.stButton button {background:#f45b0b; color:white; border:0; border-radius:4px; font-weight:600;}
.stButton button:hover {background:#c8490a; color:white;}
[data-testid="stExpander"] {background:#f7f0e5; border:1px solid #d5c9b9; border-radius:8px;}
[data-testid="stFileUploader"] {background:#f7f0e5; padding:8px; border-radius:6px;}
</style>''',unsafe_allow_html=True)

def heading(text,kind='hero'):
    st.markdown(f'<h1 class="editorial {kind}">{text}</h1>',unsafe_allow_html=True)

if 'page' not in st.session_state: st.session_state.page='welcome'
if 'results' not in st.session_state: st.session_state.results=None
if 'style' not in st.session_state: st.session_state.style='Office'
if st.session_state.page=='welcome':
    heading('Welcome to My Wardrobe')
    st.markdown('<p style="text-align:center">Your personal outfit studio</p>',unsafe_allow_html=True)
    if st.button('Enter wardrobe',type='primary'):
        st.session_state.page='wardrobe'; st.rerun()
else:
    heading('What’s in your Wardrobe?')
    if st.button('← Welcome'):
        st.session_state.page='welcome'; st.rerun()
    st.caption('Upload one garment per photo, preferably on a plain light background.')
    cats=['Coats','Pants','Tops','Scarves','Accessories']
    cols=st.columns(len(cats))
    for col,cat in zip(cols,cats):
        with col:
            heading('Shirts' if cat=='Tops' else cat,'section')
            with st.expander('Manage '+cat):
                uploads=st.file_uploader('Add '+cat,type=['jpg','jpeg','png','webp'],accept_multiple_files=True,key='upload_'+cat)
                if st.button('Save photos',key='save_'+cat):
                    if not uploads: st.warning('Choose photos first.')
                    else:
                        try:
                            prepared=[]
                            for file in uploads:
                                data,rgb,tex=analyze_image(file.getvalue())
                                prepared.append((cat,file.name,data,*map(float,rgb),tex))
                            with connect() as con:
                                con.executemany('INSERT INTO clothes(category,name,image,r,g,b,texture) VALUES (?,?,?,?,?,?,?)',prepared)
                            st.session_state.results=None
                            st.success('Saved. Clear the uploader before adding more.')
                        except Exception as e: st.error(f'Could not save photos: {e}')
                for item in [i for i in load_items() if i['category']==cat]:
                    st.image(item['image'],width=110,caption=item['name'])
                    if st.button('Delete',key='del'+str(item['id'])):
                        with connect() as con: con.execute('DELETE FROM clothes WHERE id=?',(item['id'],))
                        st.session_state.results=None; st.rerun()
    st.divider()
    heading('Choose a style','section')
    style=st.radio('Style',STYLES,horizontal=True,key='style',label_visibility='collapsed')
    descriptions={'Office':'Coordinated hues and neutral pieces; balanced texture.',
                  'Colorful':'Vivid colors and analogous or complementary hues.',
                  'Serious':'Dark, muted colors and smoother-looking textures.'}
    st.caption(descriptions[style])
    items=load_items(); groups=[[i for i in items if i['category']==c] for c in CATEGORIES]
    st.caption('Requires a top and pants. One item per available category. Scores are heuristic, not fashion judgments.')
    if st.button('Analyze wardrobe',type='primary'):
        st.session_state.results=None
        if not groups[0] or not groups[1]: st.warning('Add at least one top and one pair of pants.')
        else:
            count=int(np.prod([len(g) for g in groups if g]))
            if count>100000: st.error('Too many combinations (maximum 100,000).')
            else:
                ranked=[]
                for combo in itertools.product(*[g for g in groups if g]):
                    s,c,t=score(combo,style); ranked.append((s,c,t,combo))
                ranked.sort(key=lambda x:x[0],reverse=True)
                st.session_state.results=(style,ranked[:10])
    result=st.session_state.results
    if result and result[0]==style:
        results=result[1]
        st.subheader('Best matching outfit — '+style)
        s,c,t,combo=results[0]
        st.image(collage(combo),caption='Collage of your own clothing photos',width=480)
        st.write(f'Compatibility: **{s*100:.1f}/100** · Color: {c*100:.1f} · Texture: {t*100:.1f}')
        st.subheader('Top outfit suggestions')
        for n,(s,c,t,combo) in enumerate(results,1):
            with st.expander(f'{n}. Compatibility {s*100:.1f}/100'):
                st.write(' · '.join(i['name'] for i in combo))
                st.write(f'Color: {c*100:.1f} | Texture: {t*100:.1f}')
                st.image(collage(combo),width=360)
    elif result:
        st.info('Style changed. Analyze again to see the new ranking.')
