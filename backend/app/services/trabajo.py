from app.db.registro_tables import material_piezas
from app.services.materiales import cortar
"""Ejecución real: identidad aprobada, vidrio único y stock en una transacción."""
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import hashlib
import json
from sqlalchemy import select, insert, update, func
from app.db.registro_tables import (trabajadores, instalaciones, vehiculos,
    confirmaciones_trabajo as confirmaciones, vidrios_realizados as realizados,
    inventario, inventario_movimientos)

BOGOTA = ZoneInfo('America/Bogota')

class TrabajoError(ValueError):
    pass


def trabajador(db, email, bloquear=False):
    q = select(trabajadores).where(trabajadores.c.email == email.lower(), trabajadores.c.activo.is_(True))
    if bloquear: q = q.with_for_update()
    return db.execute(q).mappings().first()


def opciones(desglose):
    if not desglose or desglose.get('ejecucion_version') != 1:
        return []
    if desglose.get('orden_garantia'):return desglose['orden_garantia']['vidrios']
    if desglose.get('orden_servicio') and not desglose.get('plan_vidrios'):
        productos=desglose.get('recepcion_cliente',{}).get('productos',[])
        from app.core.catalogo_productos import es_producto_instalable
        if not any(es_producto_instalable(p) for p in productos):return []
        tipos=[('parabrisas',None),('laterales_delanteros',None),('laterales_traseros',None),('luneta',None),('sunroof_simple',None),('sunroof_doble','delantero'),('sunroof_doble','trasero')]
        plan=[{'vidrio_id':v,'panel':p,'tecnologia_id':'','opacidad_id':'','pelicula_seguridad':False} for v,p in tipos]
        return [dict(v,sku=None,opcional=True,material_pendiente=True,pieza_id=None) for v in opciones({'ejecucion_version':1,'plan_vidrios':plan})]
    resultado = []
    for i, d in enumerate(desglose.get('plan_vidrios',[])):
        tipo = d['vidrio_id']
        material = 'pelicula_seguridad' if d.get('pelicula_seguridad') else 'polarizado'
        sku = d.get('material_sku') or f"{d['tecnologia_id']}:{d['opacidad_id']}:{material}"
        if tipo in ('laterales_delanteros', 'laterales_traseros'):
            zona = 'delantero' if tipo == 'laterales_delanteros' else 'trasero'
            partes = [(f'lateral_{lado}', f'Lateral {lado} {zona}', 12500, False) for lado in ('derecho','izquierdo')]
            partes += [(f'custodia_{lado}', f'Custodia {lado} {zona}', 6250, True) for lado in ('derecho','izquierdo')]
        else:
            label = {'parabrisas':'Parabrisas', 'luneta':'Panorámico trasero', 'sunroof_simple':'Sunroof sencillo', 'sunroof_doble':f"Sunroof doble · {d.get('panel')}"}[tipo]
            partes = [('unico', label, 25000, False)]
        for key, label, tarifa, opcional in partes:
            resultado.append({'slot':f'{i}:{key}', 'vidrio':label,'tipo':tipo, 'sku':sku,
                'tecnologia_id':d['tecnologia_id'], 'opacidad':d['opacidad_id'], 'material':material,
                'valor_cop':tarifa,'opcional':opcional, 'asignado_id':d.get('instalador_id') if len(d.get('instalador_id',''))==36 else None,
                'ancho_cm':None if opcional else d.get('ancho_cm'),
                'largo_cm':None if opcional else d.get('largo_cm'),
                'pieza_id':d.get('pieza_id'), 'producto_solicitado':d.get('producto_solicitado')})
    return resultado


def buscar(db, placa):
    normal = ''.join(placa.upper().split())
    q = select(instalaciones.c.id, instalaciones.c.fecha, instalaciones.c.estado, instalaciones.c.desglose_precios, vehiculos.c.placa).join(vehiculos, instalaciones.c.vehiculo_id == vehiculos.c.id).where(func.replace(func.upper(vehiculos.c.placa), ' ', '') == normal,instalaciones.c.estado=='en_proceso').order_by(instalaciones.c.id.desc()).limit(30)
    materiales=[{'sku':r['sku'],'tecnologia_id':r['tecnologia_id'],'opacidad':r['opacidad_id'],'material':r['material']} for r in db.execute(select(inventario).order_by(inventario.c.sku)).mappings()]
    resultados = []
    for row in db.execute(q).mappings():
        if (row['desglose_precios'] or {}).get('orden_servicio'):continue
        slots = opciones(row['desglose_precios'])
        if not slots: continue  # Histórico anterior al cambio: nunca descontar por segunda vez.
        hechos = set(db.execute(select(realizados.c.slot).where(realizados.c.instalacion_id == row['id'])).scalars())
        resultados.append({'id':row['id'], 'placa':row['placa'], 'fecha':row['fecha'], 'estado':row['estado'],
                           'garantia':row['desglose_precios'].get('orden_garantia'), 'orden_servicio':bool(row['desglose_precios'].get('orden_servicio')), 'piezas':[dict(p) for p in db.execute(select(material_piezas)).mappings()], 'materiales':materiales if row['desglose_precios'].get('orden_servicio') else [], 'vidrios':[v | {'realizado':v['slot'] in hechos} for v in slots]})
    return resultados


def confirmar(db, email, solicitud):
    """El llamador hace commit; cualquier error revierte todo, incluido el inventario."""
    persona = trabajador(db, email, bloquear=True)
    if not persona: raise TrabajoError('Gerencia debe aprobar tu cuenta en esta sede antes de registrar trabajos.')
    datos = solicitud.model_dump(mode='json')
    for vidrio in datos['vidrios']:
        if vidrio.get('pieza_id') is None:vidrio.pop('pieza_id',None)
    huella = hashlib.sha256(json.dumps(datos, sort_keys=True).encode()).hexdigest()
    anterior = db.execute(select(confirmaciones).where(confirmaciones.c.id == str(solicitud.id))).mappings().first()
    if anterior:
        if anterior['trabajador_id'] != persona['id'] or anterior['solicitud_hash'] != huella:
            raise TrabajoError('La confirmación ya existe con otros datos.')
        return {'confirmado':True, 'repetido':True}
    venta = db.execute(select(instalaciones).where(instalaciones.c.id == solicitud.instalacion_id).with_for_update()).mappings().first()
    if not venta: raise TrabajoError('La instalación no existe en esta sede.')
    if venta['estado'] == 'anulado': raise TrabajoError('Esta instalación está anulada.')
    garantia=(venta['desglose_precios'] or {}).get('orden_garantia')
    if garantia and garantia.get('instalador_id') and garantia['instalador_id']!=persona['id']:raise TrabajoError('Esta garantía está asignada a otro instalador.')
    slots = {v['slot']:v for v in opciones(venta['desglose_precios'])}
    if not slots: raise TrabajoError('Este registro es anterior al nuevo control de trabajo; no puede descontarse nuevamente.')
    hechos = set(db.execute(select(realizados.c.slot).where(realizados.c.instalacion_id == venta['id'])).scalars())
    nuevos = []
    consumos = defaultdict(int)
    cortes_piezas = []
    for corte in solicitud.vidrios:
        if corte.slot not in slots or corte.slot in hechos:
            raise TrabajoError('Uno de los vidrios ya fue confirmado o no pertenece a esta instalación. Actualiza la búsqueda.')
        hechos.add(corte.slot)
        slot = slots[corte.slot]
        if slot.get('asignado_id') and slot['asignado_id']!=persona['id']:raise TrabajoError('Este vidrio está asignado a otro instalador.')
        if garantia and slot.get('instalador_id',persona['id'])!=persona['id']:raise TrabajoError('Este vidrio está asignado a otro instalador.')
        if slot.get('material_pendiente'):
            material=db.execute(select(inventario).where(inventario.c.sku==corte.material_sku)).mappings().first()
            if not material:raise TrabajoError('Selecciona el material y la opacidad utilizados para cada vidrio.')
            slot=dict(slot,sku=material['sku'])
        elif corte.material_sku is not None and corte.material_sku!=slot['sku']:
            raise TrabajoError('El material no coincide con la orden existente.')
        pieza_asignada = slot.get('pieza_id')
        if pieza_asignada and corte.pieza_id and str(corte.pieza_id) != str(pieza_asignada):
            raise TrabajoError('La pieza seleccionada no coincide con el material asignado a este vidrio.')
        pieza_id = str(corte.pieza_id) if corte.pieza_id else (str(pieza_asignada) if pieza_asignada else None)
        if not pieza_id:
            candidatas = db.execute(select(material_piezas.c.id).where(material_piezas.c.sku==slot['sku'], material_piezas.c.estado.in_(['exhibido','exhibida'])).limit(2)).scalars().all()
            if len(candidatas) == 1:
                pieza_id = str(candidatas[0])
            elif len(candidatas) > 1:
                raise TrabajoError('Selecciona el rollo o parte en uso para este vidrio.')
        if corte.tipo_parabrisas != 'normal' and slot['tipo'] != 'parabrisas':
            raise TrabajoError('La categoría camión/buseta solo se aplica al parabrisas delantero.')
        tarifa = 35000 if corte.tipo_parabrisas != 'normal' else slot['valor_cop']
        if garantia and not slot.get('remunerada',garantia.get('remunerada',True)):tarifa=0
        label = slot['vidrio'] + (f' · {corte.tipo_parabrisas}' if corte.tipo_parabrisas != 'normal' else '')
        cm = int(corte.metros * 100)
        if pieza_id:
            cortes_piezas.append((pieza_id,slot['sku'],cm,corte.slot))
        elif db.execute(select(material_piezas.c.id).where(material_piezas.c.sku==slot['sku']).limit(1)).first():
            raise TrabajoError('Selecciona el rollo o parte en uso para este vidrio.')
        consumos[slot['sku']] += cm
        nuevos.append({'confirmacion_id':str(solicitud.id),'instalacion_id':venta['id'], 'slot':corte.slot,
                       'vidrio':label, 'sku':slot['sku'],'cortado_cm':cm,'valor_cop':tarifa})
    if venta['desglose_precios'].get('orden_servicio') and '4:unico' in hechos and ({'5:unico','6:unico'} & hechos):
        raise TrabajoError('Un vehículo no puede registrar simultáneamente sunroof sencillo y doble.')
    ahora = datetime.now(timezone.utc)
    db.execute(insert(confirmaciones).values(id=str(solicitud.id), instalacion_id=venta['id'], trabajador_id=persona['id'], solicitud_hash=huella, created_at=ahora))
    for pid,sku,cm,slot in sorted(cortes_piezas):
        try:cortar(db,pid,sku,cm,email,str(solicitud.id),slot)
        except ValueError as e:raise TrabajoError(str(e))
    for sku, cm in sorted(consumos.items()):
        if not any(psku == sku for _, psku, _, _ in cortes_piezas):
            r = db.execute(update(inventario).where(inventario.c.sku == sku, ((inventario.c.disponible_cm.is_(None)) | (inventario.c.disponible_cm >= cm))).values(disponible_cm=inventario.c.disponible_cm-cm))
            if r.rowcount != 1: raise TrabajoError('No hay material suficiente para los metros ingresados. Revisa el corte y el inventario.')
        db.execute(insert(inventario_movimientos).values(sku=sku, instalacion_id=venta['id'], confirmacion_id=str(solicitud.id), cantidad_cm=-cm, motivo=f'Corte confirmado · {persona["nombre"]}'))
    # Un fijo acompaña a su lateral solo cuando ambos los hace la misma persona.
    # La orden está bloqueada: también se cubren confirmaciones separadas.
    ajustes=[]
    if not garantia:
        previos=list(db.execute(select(realizados).join(confirmaciones,confirmaciones.c.id==realizados.c.confirmacion_id).where(realizados.c.instalacion_id==venta['id'],confirmaciones.c.trabajador_id==persona['id'])).mappings())
        propios={r['slot'] for r in previos}|{r['slot'] for r in nuevos}
        for r in nuevos:
            lateral=r['slot'].replace(':custodia_',':lateral_')
            if ':custodia_' in r['slot'] and lateral in propios:r['valor_cop']=0
        for r in previos:
            lateral=r['slot'].replace(':custodia_',':lateral_')
            if ':custodia_' in r['slot'] and lateral in propios and r['valor_cop']:
                db.execute(update(realizados).where(realizados.c.id==r['id']).values(valor_cop=0))
                ajustes.append((r['confirmacion_id'],r['vidrio']))
    db.execute(insert(realizados), nuevos)
    desglose = dict(venta['desglose_precios'])
    desglose['mano_obra']=[dict(m,valor_cop=0) if (m.get('confirmacion_id'),m.get('vidrio')) in ajustes else m for m in desglose.get('mano_obra',[])]
    desglose['mano_obra'] = list(desglose.get('mano_obra', [])) + [
        {'instalador_id':persona['id'],'instalador':persona['nombre'],'vidrio':n['vidrio'],'panel':None,
         'valor_cop':n['valor_cop'],'confirmado_en':ahora.isoformat(),'confirmacion_id':str(solicitud.id)} for n in nuevos]
    from app.services.proceso import estado_por_condiciones
    estado = estado_por_condiciones(db, {'id': venta['id'], 'desglose_precios': desglose, 'estado': venta['estado']})
    campos={'desglose_precios':desglose,'estado':estado}
    if desglose.get('orden_servicio'):
        from app.core.catalogs import label_for
        zonas=list(venta['zonas'] or [])
        asignaciones=list(venta['asignaciones_instaladores'] or [])
        for n in nuevos:
            mat=db.execute(select(inventario).where(inventario.c.sku==n['sku'])).mappings().one()
            try: tecnologia=label_for('tecnologias',mat['tecnologia_id'])
            except (KeyError, StopIteration): tecnologia=mat['tecnologia_id']
            zonas.append({'vidrio':n['vidrio'],'tecnologia':tecnologia,'opacidad':mat['opacidad_id'],'material':mat['material'],'cortado_cm':n['cortado_cm']})
            asignaciones.append({'vidrio':n['vidrio'],'instalador':persona['nombre']})
        campos.update(zonas=zonas,asignaciones_instaladores=asignaciones)
    db.execute(update(instalaciones).where(instalaciones.c.id == venta['id']).values(**campos))
    return {'confirmado':True,'ganado_cop':sum(n['valor_cop'] for n in nuevos),'metros':sum(consumos.values())/100}


def resumen(db, email):
    persona = trabajador(db, email)
    if not persona:
        return {'asignado':False, 'mensaje':'Gerencia debe crear y aprobar tu cuenta de instalador en esta sede.'}
    ahora = datetime.now(BOGOTA)
    inicio = ahora.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    fin = inicio.replace(year=inicio.year+1,month=1) if inicio.month == 12 else inicio.replace(month=inicio.month+1)
    corte = inicio.replace(day=16)
    base = realizados.join(confirmaciones, realizados.c.confirmacion_id == confirmaciones.c.id)
    filtro = (confirmaciones.c.trabajador_id == persona['id'], confirmaciones.c.created_at >= inicio, confirmaciones.c.created_at < fin)
    def suma(extra=()):
        return db.execute(select(func.coalesce(func.sum(realizados.c.valor_cop),0)).select_from(base).where(*filtro,*extra)).scalar_one()
    filas = db.execute(select(realizados.c.vidrio, realizados.c.cortado_cm, realizados.c.valor_cop,
        confirmaciones.c.created_at, confirmaciones.c.instalacion_id).select_from(base).where(*filtro).order_by(confirmaciones.c.created_at.desc(),realizados.c.id.desc()).limit(100)).mappings()
    return {'asignado':True,'nombre':persona['nombre'],'mes':ahora.strftime('%Y-%m'),
            'ganado_mes_cop':suma(), 'primera_quincena_cop':suma((confirmaciones.c.created_at < corte,)),
            'segunda_quincena_cop':suma((confirmaciones.c.created_at >= corte,)), 'trabajos':[dict(f) for f in filas]}
