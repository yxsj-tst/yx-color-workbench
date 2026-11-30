"""Isolated test installation anchor and real-filter fixture helpers."""
import json
import uuid


def attach_filter(fixture, host, directory):
    anchor=host/'config/obs-studio/yx-p4-installation.json'
    if not anchor.exists():
        with anchor.open('x',encoding='utf-8') as output:
            json.dump(dict(schema='scratch-installation-v0',installation_id=str(uuid.uuid4())),output)
    installation=json.loads(anchor.read_text(encoding='utf-8'))['installation_id']
    uuid.UUID(installation)
    scene=next(s for s in fixture['sources'] if s['id']=='scene')
    product=scene['settings'].pop('yx_p4_product')
    filter_id=str(uuid.uuid4())
    assert not scene.get('filters')
    scene['filters']=[dict(id='p4-identity-filter',versioned_id='p4-identity-filter',
        name='P4 Identity Filter',uuid=str(uuid.uuid4()),enabled=True,
        settings=dict(p4_filter_instance_id=filter_id,yx_p4_product=product))]
    request=dict(installation_id=installation,obs_context_id=fixture['modules']['yx_p4_context']['obs_context_id'],
        obs_source_uuid=scene['uuid'],filter_instance_id=filter_id)
    path=directory/'identity-request.json'
    path.write_text(json.dumps(request),encoding='utf-8')
    return anchor,path,request


def product_settings(scene, full):
    if not full: return scene['settings']
    filters=[f for f in scene.get('filters',[]) if f['id']=='p4-identity-filter']
    assert len(filters)==1
    return filters[0]['settings']
