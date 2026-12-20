import press as p
from tempfile import TemporaryDirectory
from types import SimpleNamespace
with TemporaryDirectory() as tmp:
    p.root=p.Path(tmp)
    p.log=p.root/'history.jsonl'
    p.args=SimpleNamespace(fresh=False)
    c=p.demo()
    def fake(url,**kw):
        if kw:return dict(config=dict(iiif_url='test'),data=[dict(image_id=k,id=k,title='Eclipse',is_public_domain=k!='private') for k in ('private','first','duplicate','last')])
        if 'last' in url:
            b=p.io.BytesIO()
            p.Image.new('L',(500,500)).save(b,'PNG')
            return b.getvalue()
        return (p.root/'sample.png').read_bytes()
    p.get=fake
    h=p.choose(c,['eclipse'],[])
    assert h['id']=='first'
    assert p.choose(c,[],[h])==h
    p.args.fresh=True
    assert p.choose(c,['eclipse'],[h])['id']=='last'
    for style in ['xerox','dots','inverse']:
        path=p.root/(style+'.png')
        p.render(c,h,style,path)
        assert p.Image.open(path).size==(750,1050)
