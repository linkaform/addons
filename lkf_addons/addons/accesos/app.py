# -*- coding: utf-8 -*-
### Linkaform Modules / Archivo de Módulo ###
'''
Este archivo proporciona las funcionalidades modulares de LinkaForm. Con estas funcionalidades,
podrás utilizar la plataforma LinkaForm de manera modular, como un Backend as a Service (BaaS).

Licencia BSD
Copyright (c) 2024 Infosync / LinkaForm.
Todos los derechos reservados.

Se permite la redistribución y el uso en formas de código fuente y binario, con o sin modificaciones, siempre que se cumplan las siguientes condiciones:

1. Se debe conservar el aviso de copyright anterior, esta lista de condiciones y el siguiente descargo de responsabilidad en las redistribuciones del código fuente.
2. Se debe reproducir el aviso de copyright anterior, esta lista de condiciones y el siguiente descargo de responsabilidad en la documentación y/u otros materiales proporcionados con las distribuciones en formato binario.
3. Ni el nombre del Infosync ni los nombres de sus colaboradores pueden ser utilizados para respaldar o promocionar productos derivados de este software sin permiso específico previo por escrito.

Propósito
El propósito de este archivo es ser auto documentable y adaptable, facilitando la reutilización
de gran parte del código en otros módulos simplemente copiando y pegando las secciones necesarias.

Instrucciones
1. Al copiar secciones de código, asegúrate de incluir la documentación correspondiente.
2. Al crear un nuevo archivo o módulo, copia las instrucciones y las generales aplicables a cada archivo.
3. Puedes basarte en la carpeta `_templates` o sus archivos para crear nuevos módulos.
'''

### Archivo de Modulo ###
'''
Este archivo define las funciones generales del módulo. Por conveniencia, se nombra `app.py`.

Si tienes más de una aplicación, puedes:
    a. Crear una carpeta llamada `app`.
    b. Guardar los archivos a nivel raíz.
    c. Nombrar los archivos por conveniencia o estándar: `app_utils.py`, `utils.py`, `xxx_utils.py`.
'''
import pytz, logging, tempfile, os, uuid, simplejson, requests, jwt, arrow, threading, random, time, unicodedata
import sys, json, base64, urllib.parse
import time as time_module
import re
from math import ceil
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from bson import ObjectId
from datetime import datetime, timedelta, time, date
from google.oauth2 import service_account
from google.auth.transport.requests import Request
from pdf2image import convert_from_bytes
from zipfile import ZipFile

from linkaform_api import base, generar_qr

from .model import AccesosModel
from lkf_addons.tools.OcrMixin import OcrMixin
from .push_notificaciones import PushMixin

### Objeto o Clase de Módulo ###
'''
Cada módulo puede tener múltiples objetos, configurados en clases.
Estos objetos deben heredar de `base.LKF_Base` y de cualquier módulo dependiente necesario.
Al utilizar `super()` en el método `__init__()`, heredamos las variables de configuración de la clase.

Además, se pueden heredar funciones de cualquier clase antecesora usando el método `super()`.
'''

#! Marca que pone el kiosko facial (Sanic) en `properties` cuando inicia o cierra el turno
#! de un empleado: el registro lo crea la sesion del kiosko, pero es de ese empleado.
KIOSKO_PROP = 'kiosko_facial'
_KIOSK_USERS_CACHE = {}  # account_id -> (user_ids, expira)


class Accesos(PushMixin, OcrMixin, AccesosModel):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
        #--Variables
        # Module Globals#
        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)

        self.PERMISSION_MODULE_MAP = {
            # ── Bitacoras ─────────────────────────────────────────────────────────────
            "bitacoras": [
                # web (módulo accesos)
                "entradas",
                "salidas",
                "accesos_hoy",
                "todos_accesos",
                "vehiculos_dentro",
                "vehiculos_todos",
                "equipos_dentro",
                "equipos_todos",
                # mobile (módulo bitacoras)
                "bit_personal_todas",
                "bit_personal_entradas",
                "bit_personal_salidas",
                "bit_vehiculos_todas",
                "bit_vehiculos_dentro",
                "bit_equipos_todas",
                "bit_equipos_dentro",
                "bitacora_transportista"
            ],
            # ── Accesos ───────────────────────────────────────────────────────────────
            "accesos": [
                "nuevo_acceso",
            ],
            # ── Rondines ──────────────────────────────────────────────────────────────
            "rondines": [
                "nuevo_rondin",
                "rondines_todos",
                "rondines_nuevos",
                "rondines_en_progreso",
                "rondines_pausados",
                "rondines_finalizados",
                "rondines_check_areas",
                "rondines_incidencias",
                "rondines_recorridos",
                "nueva_area_rondin",
                "areas_rondin_todos",
            ],
            # ── Articulos ─────────────────────────────────────────────────────────────
            "articulos": [
                "nuevo_paquete",
                "paquetes_pendientes",
                "paquetes_entregados",
                "paquetes_todos",
                "nuevo_articulo_perdido",
                "articulos_perdidos_pendientes",
                "articulos_perdidos_entregados",
                "articulos_perdidos_todos",
                "nuevo_articulo_concesionado",
                "articulos_concesionados_pendientes",
                "articulos_concesionados_parciales",
                "articulos_concesionados_devueltos",
                "articulos_concesionados_todos",
            ],
            # ── Incidencias ───────────────────────────────────────────────────────────
            "incidencias": [
                "nueva_incidencia",
                "incidencias_abiertas",
                "incidencias_cerradas",
                "incidencias_todos",
                # fallas
                "nueva_falla",
                "fallas_abiertas",
                "fallas_cerradas",
                "fallas_todos",
            ],
            # ── Notas ─────────────────────────────────────────────────────────────────
            "notas": [
                "turno_nueva_nota",
                "turno_notas_pendientes",
                "turno_cerrada_nota",
                "turno_todas_nota",
                "nueva_nota",
                "notas_pendientes",
                "notas_cerradas",
                "notas_todos",
            ],
            # ── Pases ─────────────────────────────────────────────────────────────────
            "pases": [
                "nuevo_pase",
                "pases_activos",
                "pases_por_autorizar",
                "pases_en_proceso",
                "todos_pases",
                "pases_todos",
            ],
            # ── Turnos ────────────────────────────────────────────────────────────────
            "turnos": [
                "turno_inicio_cierre",
                "iniciar_cerrar_turno",
            ],
            # ── Reportes ──────────────────────────────────────────────────────────────
            # Sin items activos en el catálogo actual (no tienen href/route)
            "reportes": [
                "turno_reportes"
            ],
        }

    def get_users_ids(self):
        query = [
            {"$match": {
                "form_id": self.CONF_ACCESOS,
                "deleted_at": {"$exists": False},
            }},
            {"$project": {
                "_id": 0,
                "user_id": f"$answers.{self.EMPLOYEE_OBJ_ID}.{self.mf['id_usuario']}",
            }},
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = []
        if data:
            DISCARD_USERS = [self.user.get('parent_id')]
            for item in data:
                if item.get('user_id') and item['user_id'] not in DISCARD_USERS:
                    format_data.append(self.unlist(item['user_id']))
            format_data = set(format_data)
            format_data = list(format_data)
        return format_data

    def format_menus(self, data):
        """
        Formatea los datos de los registros obtenidos en el catalogo de ELEMENTOS MENU
        para obtener los menus.
        """
        f = self.menu_catalog_fields
        format_data = []
        for item in data:
            format_data.append({
                # Módulo
                "menu_key":           item.get(f['catalog_menu_key']),
                "menu":               item.get(f['catalog_menu']),
                "menu_order":         item.get(f['catalog_menu_order']),
                "menu_icon":          item.get(f['catalog_menu_icon']),
                "menu_columns":       item.get(f['catalog_menu_columns']),
                # Sección
                "seccion_key":        item.get(f['catalog_seccion_key']),
                "seccion":            item.get(f['catalog_seccion']),
                "seccion_order":      item.get(f['catalog_seccion_order']),
                "seccion_column":     item.get(f['catalog_seccion_column']),
                "seccion_icon":       item.get(f['catalog_seccion_icon']),
                "seccion_icon_color": item.get(f['catalog_seccion_icon_color']),
                # Item
                "elemento":           item.get(f['catalog_elemento']),
                "key":                item.get(f['catalog_key']),
                "type":               item.get(f['catalog_type']),
                "item_order":         item.get(f['catalog_item_order']),
                "href_web":           item.get(f['catalog_href_web']),
                "route_mobile":       item.get(f['catalog_route_mobile']),
                "plataforms":         item.get(f['catalog_plataforms']),
            })
        return format_data

    def get_format_user_menus(self, filter_keys=None):
        """
        Obtiene los menus por default del catalogo de ELEMENTOS MENU.
        """
        selector = {}
        if filter_keys:
            selector = {f"answers.{self.menu_catalog_fields['catalog_key']}": {"$in": filter_keys}}

        mango_query = {
            "selector": selector,
            "limit": 10000,
        }
        data = self.format_menus(self.lkf_api.search_catalog(self.MENUS_CATALOG_ID, mango_query))
        return data

    def _existing_menu_record_id(self, user_id):
        """
        Busca si el usuario ya tiene un registro en la forma nueva CONFIGURACION_MENUS.
        """
        query = [
            {"$match": {
                "form_id": self.MENUS_FORM,
                "deleted_at": {"$exists": False},
                f"answers.{self.USUARIOS_OBJ_ID}.{self.menu_form_fields['usuario_id']}": user_id,
            }},
            {"$sort": {"_id": -1}},
            {"$limit": 1},
            {"$project": {"_id": 1}},
        ]
        record = self.format_cr(self.cr.aggregate(query), get_one=True)
        return record.get('_id') if record else None

    '''
    funciones internas: son funciones que solo se pueden mandar llamar dentro de este archivo. Si se hereda la clase
    esta función no puede ser invocada.

    pep-0008:
        _single_leading_underscore:
        weak “internal use” indicator. E.g. from M import * does not import objects whose names start with an underscore.
    '''

    def get_mongo_string_list(func):
        def wrapper(self, *args, **kwargs):
            config = func(self, *args, **kwargs)
            match_query_custom = config.get('query', {})
            form_id = config.get('form_id')
            project_fields = config.get('project', {})
            match_query = {"deleted_at": {"$exists": False}}
            if form_id:
                match_query["form_id"] = form_id
            match_query.update(match_query_custom)
            query = [{"$match": match_query}, {"$project": {"_id": 0, **project_fields}}]
            data = self.format_cr(self.cr.aggregate(query))
            format_data = []
            if data:
                for item in data:
                    format_data.append(item.get("value"))
                format_data = list(set(format_data))
            return format_data
        return wrapper

    def _do_access(self, access_pass, location, area, data):
        '''
        Registra el acceso del pase de entrada a ubicación.
        solo puede ser ejecutado después de revisar los accesos
        '''
        employee =  self.get_employee_data(email=self.user.get('email'), get_one=True)
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_ACCESOS)
        metadata.update({
            'properties': {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Ingreso de Personal",
                    "Action": 'Do Access',
                    "File": "accesos/app.py"
                }
            },
        })
        # metadata['folio'] = self.create_poruction_lot_number()

        try:
            pase = {
                    f"{self.mf['nombre_visita']}": access_pass['nombre'],
                    f"{self.mf['curp']}":access_pass['curp'],
                    ### Campos Select
                    f"{self.mf['empresa']}":[access_pass.get('empresa'),],
                    f"{self.pase_entrada_fields['perfil_pase_id']}": [access_pass['tipo_de_pase'],],
                    f"{self.pase_entrada_fields['tipo_de_pase_select']}": [access_pass.get('tipo_de_pase', 'visita'),],
                    # f"{self.pase_entrada_fields['status_pase']}":[access_pass['estatus'],],
                    f"{self.pase_entrada_fields['status_pase']}":['Activo',],
                    f"{self.pase_entrada_fields['foto_pase_id']}": access_pass.get("foto",[]), #[access_pass['foto'],], #.get('foto','')
                    f"{self.pase_entrada_fields['identificacion_pase_id']}": access_pass.get("identificacion",[]) #[access_pass['identificacion'],], #.get('identificacion','')
                    }
        except Exception as e:
            self.LKFException({"msg":f"Error al crear registro ingreso, no se encontro: {e}"})

        answers = {
            f"{self.mf['tipo_registro']}": 'entrada',
            f"{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}":{
                f"{self.f['location']}":location,
                f"{self.f['area']}":area
                },
            f"{self.PASE_ENTRADA_OBJ_ID}":pase,
            f"{self.mf['codigo_qr']}": str(access_pass['_id']),
            # La ficha de Empleados no trae zona horaria ('timezone' no viene en
            #   employee_fields), asi que antes siempre quedaba America/Monterrey
            #   aunque el usuario estuviera en otra zona (unitedbrands, Santo
            #   Domingo: entradas 2 h atras). Misma zona que la salida.
            f"{self.mf['fecha_entrada']}":self.today_str(self._zona_empleado(), date_format='datetime'),
        }
        list_vehiculos = self._answers_vehiculos(data.get('vehiculo', []))
        if list_vehiculos:
            answers[self.mf['grupo_vehiculos']] = list_vehiculos

        list_equipos = self._answers_equipos(data.get('equipo', []))
        if list_equipos:
            answers[self.mf['grupo_equipos']] = list_equipos

        gafete = data.get('gafete',{})
        if gafete:
            gafete_ans = {}
            gafete_ans[self.GAFETES_CAT_OBJ_ID] = {self.gafetes_fields['gafete_id']:gafete.get('gafete_id')}
            gafete_ans[self.LOCKERS_CAT_OBJ_ID] = {self.mf['locker_id']:gafete.get('locker_id')}
            gafete_ans[self.mf['documento']] = gafete.get('documento_garantia')
            answers.update(gafete_ans)
            self.update_gafet_status(answers)


        comment = data.get('comentario_acceso',[])
        comments_pase = data.get('comentario_pase',[])
        if comment or comments_pase:
            comment_list = []
            for c in comment:
                if c.get('comentario_pase'):
                    comment_list.append(
                        {
                            self.bitacora_fields['comentario']: c.get('comentario_pase'),
                            self.bitacora_fields['tipo_comentario'] :c.get('tipo_de_comentario').lower().replace(' ', '_')
                        }
                    )
            for c in comments_pase:
                if c.get('comentario_pase'):
                    comment_list.append(
                        {
                            self.bitacora_fields['comentario']:c.get('comentario_pase'),
                            self.bitacora_fields['tipo_comentario'] :c.get('tipo_de_comentario').lower().replace(' ', '_')
                        }
                    )
            if comment_list:
                answers.update({self.bitacora_fields['grupo_comentario']:comment_list})

        visit_list = data.get('visita_a',[])
        if visit_list:
            visit_list2 = []
            for c in visit_list:
                visit_list2.append(
                   { f"{self.bitacora_fields['visita']}":{
                       self.bitacora_fields['visita_nombre_empleado']:c.get('nombre'),
                       self.mf['id_usuario'] :[c.get('user_id')],
                       self.bitacora_fields['visita_departamento_empleado']:[c.get('departamento')],
                       self.bitacora_fields['puesto_empleado']:[c.get('puesto')],
                       self.mf['email_visita_a'] :[c.get('email')]
                   }}
                )
            answers.update({self.bitacora_fields['visita_a']:visit_list2})

        metadata.update({'answers':answers})
        response_create = self.lkf_api.post_forms_answers(metadata)
        return response_create

    def autorizar_pase_acceso(self, answers):
        autorizado_por = {}
        #TODO FLUJO DE AUTORIZACION
        if not self.use_api or True:
            first_name = self.user.get('first_name')
            if not first_name:
                first_name = self.settings.config['USER']['name']
            autorizado_por = {self.pase_entrada_fields['autorizado_por']:first_name}
        return autorizado_por

    #---Autorizacion de pases de auto registro --------------------------------
    #   El pase de auto registro nace en por_autorizar: a la persona visitada le
    #   llega un pendiente a su inbox (CouchDB clave_{user_id}, igual que los
    #   rondines) y solo ella lo autoriza o rechaza, desde web o desde la app.
    #   Las dos llaman a autorizar_pase / rechazar_pase: escribir solo en el
    #   inbox no cambia el pase.
    AUTORIZACION_INBOX_TYPE = 'autorizacion_acceso'

    def visitados_user_ids(self, answers):
        """ Ids de usuario (como texto) de las personas visitadas del pase. El pase
        guarda el id en id_usuario (visita_a_set_format) y algunos lo traen en
        user_id_empleado: se aceptan los dos. """
        ids = []
        for visita in answers.get(self.mf['grupo_visitados'], []) or []:
            if not isinstance(visita, dict):
                continue
            empleado = visita.get(self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID, {}) or {}
            for key in (self.mf['id_usuario'], self.mf['user_id_empleado']):
                uid = self.unlist(empleado.get(key))
                if uid not in (None, '') and str(uid) not in ids:
                    ids.append(str(uid))
        return ids

    def enviar_autorizacion_inbox(self, pase_id, answers, folio='', fecha_visita='', ubicacion=''):
        """
        Deja en el inbox de cada persona visitada el pendiente para autorizar o
        rechazar el pase. Formato que espera la app (type autorizacion_acceso).

        Nunca truena: el pase ya se creo y un fallo del inbox no lo debe tumbar.

        return:
            list: ids de usuario a los que si se envio.
        """
        enviados = []
        visitados = answers.get(self.mf['grupo_visitados'], []) or []
        empleado = (visitados[0] if visitados and isinstance(visitados[0], dict) else {}).get(
            self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID, {}) or {}
        persona_visitada = empleado.get(self.mf['nombre_empleado'], '')
        ahora = self.today_str(date_format='datetime')
        for user_id in self.visitados_user_ids(answers):
            try:
                db = self.get_couch_user_db(f'clave_{user_id}')
                if db.get(str(pase_id)):
                    enviados.append(user_id)
                    continue
                db.save({
                    '_id': str(pase_id),
                    'type': self.AUTORIZACION_INBOX_TYPE,
                    'inbox': True,
                    'status': 'synced',
                    'status_user': 'new',
                    'folio': folio,
                    #! milisegundos: la bandeja de la app lo lee con moment(created_at);
                    #  en segundos la card sale con fecha de enero de 1970
                    'created_at': int(time_module.time() * 1000),
                    'updated_at': ahora,
                    'created_by_id': user_id,
                    'created_by_name': persona_visitada,
                    'record': {
                        'pase_id': str(pase_id),
                        'folio': folio,
                        'origen': 'auto_registro',
                        'ubicacion': ubicacion or '',
                        'visitante_nombre': answers.get(self.pase_entrada_fields['walkin_nombre']) or '',
                        'visitante_empresa': answers.get(self.pase_entrada_fields['walkin_empresa']) or '',
                        'visitante_telefono': answers.get(self.pase_entrada_fields['walkin_telefono']) or '',
                        'visitante_foto': answers.get(self.pase_entrada_fields['walkin_fotografia']) or [],
                        'visitante_identificacion': answers.get(self.pase_entrada_fields['walkin_identificacion']) or [],
                        #---Enlace del pase (pase-update), el mismo que recibe el visitante.
                        'pase_url': answers.get(self.pase_entrada_fields['link']) or '',
                        'motivo_visita': answers.get(self.pase_entrada_fields['tema_cita']) or '',
                        'fecha_visita': fecha_visita or '',
                        'persona_visitada': persona_visitada,
                        'autorizacion_status': 'pendiente',
                        'motivo_rechazo': '',
                        'resuelto_por': '',
                        'fecha_resolucion': '',
                    },
                })
                enviados.append(user_id)
            except Exception as e:
                print(f'Warning: no se pudo enviar la autorizacion del pase {pase_id} al inbox de {user_id}: {e}')
        return enviados

    def _cerrar_autorizacion_inbox(self, pase_id, user_ids, autorizado, resuelto_por, motivo=''):
        """ Saca el pendiente del inbox de cada visitado y deja como se resolvio. """
        for user_id in user_ids:
            try:
                db = self.get_couch_user_db(f'clave_{user_id}')
                doc = db.get(str(pase_id))
                if not doc:
                    continue
                doc['inbox'] = False
                doc['status_user'] = 'completed'
                doc['updated_at'] = self.today_str(date_format='datetime')
                doc.setdefault('record', {}).update({
                    'autorizacion_status': 'autorizado' if autorizado else 'rechazado',
                    'motivo_rechazo': '' if autorizado else motivo,
                    'resuelto_por': resuelto_por,
                    'fecha_resolucion': self.today_str(date_format='datetime'),
                })
                db.save(doc)
            except Exception as e:
                print(f'Warning: no se pudo cerrar la autorizacion del pase {pase_id} en el inbox de {user_id}: {e}')

    def resolver_autorizacion_pase(self, pase_id, autorizado, motivo=''):
        """
        Autoriza o rechaza un pase en por_autorizar. Solo la persona visitada.

        - Autorizar: se guarda quien autoriza y se recalcula el estatus
          (access_pass_set_status), que con eso queda activo si el pase esta
          completo.
        - Rechazar: el pase pasa a cancelado y el motivo queda como comentario.

        args:
            pase_id (str): _id del pase de entrada.
            autorizado (bool): True autoriza, False rechaza.
            motivo (str): motivo del rechazo (obligatorio al rechazar).
        """
        if not pase_id:
            self.LKFException({'title': 'Advertencia', 'msg': 'No se recibio el pase.', 'status_code': 400})
        motivo = (motivo or '').strip()
        if not autorizado and not motivo:
            self.LKFException({'title': 'Advertencia', 'msg': 'Escribe el motivo del rechazo.', 'status_code': 400})

        record = self.get_record_by_id(pase_id) if ObjectId.is_valid(str(pase_id)) else {}
        if not record or record.get('form_id') != self.PASE_ENTRADA:
            self.LKFException({'title': 'Advertencia', 'msg': 'No se encontro el pase.', 'status_code': 404})
        answers = record.get('answers', {})
        status_field = self.pase_entrada_fields['status_pase']
        if answers.get(status_field) != 'por_autorizar':
            self.LKFException({
                'title': 'Advertencia',
                'msg': 'Este pase ya no esta por autorizar.',
                'status_code': 400,
            })

        user_id = self.user.get('user_id', self.user.get('id'))
        visitados = self.visitados_user_ids(answers)
        if str(user_id) not in visitados:
            self.LKFException({
                'title': 'Advertencia',
                'msg': 'Solo la persona visitada puede autorizar o rechazar este pase.',
                'status_code': 403,
            })

        user_data = self.lkf_api.get_user_by_id(user_id) or {}
        resuelto_por = user_data.get('name') or self.user.get('first_name') or self.user.get('email', '')

        cambios = {}
        if autorizado:
            autorizado_por = {self.pase_entrada_fields['autorizado_por']: resuelto_por}
            cambios[self.pase_entrada_fields['catalago_autorizado_por']] = autorizado_por
            answers[self.pase_entrada_fields['catalago_autorizado_por']] = autorizado_por
            cambios[status_field] = self.access_pass_set_status(answers)
        else:
            cambios[status_field] = 'cancelado'
            cambios[self.pase_entrada_fields['grupo_instrucciones_pase']] = {
                '-1': {
                    self.pase_entrada_fields['comentario_pase']: f'Rechazado por {resuelto_por}: {motivo}',
                    self.pase_entrada_fields['tipo_comentario']: 'pase',
                }
            }

        res = self.lkf_api.patch_multi_record(answers=cambios, form_id=self.PASE_ENTRADA, record_id=[str(pase_id)])
        if res.get('status_code') not in (200, 201, 202):
            self.LKFException({
                'title': 'Error',
                'msg': 'No se pudo actualizar el pase, intenta de nuevo.',
                'status_code': res.get('status_code', 400),
            })
        self._cerrar_autorizacion_inbox(pase_id, visitados, autorizado, resuelto_por, motivo)
        return {
            'status_code': 200,
            'pase_id': str(pase_id),
            'folio': record.get('folio', ''),
            'status_pase': cambios[status_field],
            'resuelto_por': resuelto_por,
        }

    def autorizar_pase(self, pase_id):
        return self.resolver_autorizacion_pase(pase_id, True)

    def rechazar_pase(self, pase_id, motivo=''):
        return self.resolver_autorizacion_pase(pase_id, False, motivo)

    def _forma_pase_tiene_campo(self, field_id):
        """ True si la forma Pase de Entrada de la cuenta tiene el campo. Si no se
        puede consultar, False: el dato opcional simplemente no se guarda. """
        try:
            forma = self.lkf_api.get_form_id_fields(self.PASE_ENTRADA)
            forma = forma[0] if isinstance(forma, list) else forma
            return any(f.get('field_id') == field_id for f in (forma or {}).get('fields', []))
        except Exception as e:
            print(f'No se pudo leer la forma de pase de entrada: {e}')
            return False

    def access_pass_create_ics(self, access_pass, answers, ics_invitation=False):
        """
        Crea archivo para envio de invitacion a google calenar
        args:
            acces_pass (json): objeto con datos de pase enviados por front
            answers (json): objeto con el pase a crear
        return:
            res (json): reponse, con archivo de ics
        """
        res = {}
        print('creating acces pass ICS')
        if ics_invitation:
            id_forma = self.PASE_ENTRADA
            id_campo = self.pase_entrada_fields['archivo_invitacion']

            fecha_desde_visita = access_pass.get("fecha_desde_visita")
            descripcion = access_pass.get("descripcion", "")
            ubicacion = self.unlist(access_pass.get("ubicaciones"))
            visita_a = access_pass.get("visita_a")
            tema_cita = access_pass.get("tema_cita", f"Cita en {ubicacion}")
            if "Usuario Actual" in visita_a:
                visita_a = self.employee.get('worker_name')
            creado_por_email = access_pass.get("link", {}).get("creado_por_email")
            nombre = access_pass.get("nombre")
            email = access_pass.get("email")
            #TODO poner mails de la getne vistiada
            #answers...
            attendee_ids = [{"email": email, "nombre": nombre}, {"email": creado_por_email, "nombre": visita_a}]
            address = access_pass.get("address",{})
            geolocation = address.get('geolocation', [])
            if geolocation:
                geolocation = self.unlist(address.get('geolocation', [])).get('search_txt', '')
            else:
                geolocation = ubicacion
            fecha_desde_hasta = access_pass.get("fecha_desde_hasta")
            start_datetime = datetime.strptime(fecha_desde_visita, "%Y-%m-%d %H:%M:%S")
            stop_datetime = start_datetime + timedelta(hours=1)

            meeting = [
                {
                    "id": 1,
                    "start": start_datetime,
                    "stop": stop_datetime,
                    "name": tema_cita,
                    "description": descripcion,
                    "location": geolocation,
                    "allday": False,
                    "rrule": None,
                    "alarm_ids": [{"interval": "minutes", "duration": 10, "name": "Reminder"}],
                    'organizer_name': visita_a,
                    'organizer_email': creado_por_email,
                    "attendee_ids": attendee_ids,
                }
            ]

            try:
                respuesta_ics = self.upload_ics(id_forma, id_campo, meetings=meeting)
            except Exception as e:
                print(f"Error al generar o subir el archivo ICS: {e}")
                respuesta_ics = {}

            if respuesta_ics:
                res = {
                    self.pase_entrada_fields['archivo_invitacion'] : [
                            {
                                "file_name":respuesta_ics.get('file_name',''),
                                "file_url": respuesta_ics.get('file_url','')
                            }
                        ]}

        return res

    def access_pass_vista_a(self, visita_a):
        """
        Crea grupo repetitivo de personas que son vistadas para pase de entrada

        args:
            visita_a (list): lista con NOMBRES de empleados a quien se vista

        return:
            lista con elementos para visitantes de pase de entrdada
        """
        res = []
        employee = {}
        if isinstance(visita_a, str):
            if visita_a == 'Usuario Actual':
                user_id = self.user['user_id']
                employee = self.Employee.get_employee_data(user_id=self.user['user_id'], get_one=True)
                self.employee = employee
                visita_a = employee.get('worker_name')
            visita_a = [visita_a,]

        if isinstance(visita_a, dict):
            if visita_a == 'Usuario Actual':
                user_id = self.user['user_id']
                employee = self.Employee.get_employee_data(user_id=self.user['user_id'], get_one=True)
                self.employee = employee
                visita_a = {'nombre': employee.get('worker_name')}
            name = visita_a.get('nombre')
            email = visita_a.get('email')
            phone = visita_a.get('telefono')
            visita_set = {}
            if not employee and self.valid_email(email):
                employee = self.Employee.get_employee_data(email=email, get_one=True)

            if not employee and name:
                employee = self.Employee.get_employee_data(name=name, get_one=True)

            if not employee and phone:
                employee = self.Employee.get_employee_data(phone=phone, get_one=True)

            if not employee and name:
                # Nombre incompleto o con otros acentos: solo si hay un unico empleado que coincide.
                employee = self.Employee.get_employee_by_name_flexible(name)

            if employee:
                visita_set = self.visita_a_set_format(employee)
            if visita_set:
                return [visita_set,]
            else:
                return []

        set_autorizado_por = False
        if not visita_a:
            #Si no trae dato utiliza el dato del usuario que esta creando el pase
            visita_a = [self.user.get('email'),]
            set_autorizado_por = True

        for visita in visita_a:
            visita_set = {}
            if visita == 'Usuario Actual':
                user_id = self.user['user_id']
                employee = self.Employee.get_employee_data(user_id=self.user['user_id'], get_one=True)
                if not employee or not employee.get('worker_name'):
                    employee = self.Employee.get_employee_data(email=self.user.get('email'), get_one=True)
                self.employee = employee
                if employee and employee.get('worker_name'):
                    visita_set.update(self.visita_a_set_format(employee))
                else:
                    visita_set = {self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                    self.mf['nombre_empleado'] : self.user.get('username', self.user.get('email', ''))}}
                if visita_set:
                    res.append(visita_set)
                continue
            if self.valid_email(visita):
                employee = self.Employee.get_employee_data(email=visita, get_one=True)
                self.employee = employee
                # TODO REVISAR ESTOOOOOO
                if set_autorizado_por:
                    self.autorizado_por = employee.get('worker_name')
            else:
                employee = self.Employee.get_employee_data(name = visita, get_one=True)
                self.employee = employee
            visita_set.update(self.visita_a_set_format(employee))
            if visita_set and self.employee and self.employee.get('worker_name'):
                res.append(visita_set)
            else:
                visita_set = {self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                self.mf['nombre_empleado'] : visita}}
                res.append(visita_set)
        return res

    def _status_auto_activacion(self, answers, requerimientos=None):
        """
        Estatus para un pase con auto activacion (toggle "Activar pase por
        defecto" de pase-entrada). Regresa None si el pase no la trae, para que
        el llamador siga su flujo normal.

        - Se salta los requerimientos de foto/identificacion/autorizacion.
        - Pase hijo (acompanante, trae url_padre): hereda la auto activacion del
          titular, pero solo puede quedar activo si ya tiene nombre; si no,
          se queda en proceso hasta que lo completen.
        - La fecha tiene prioridad: si access_pass_set_status lo da por
          vencido, se queda vencido.
        """
        auto = str(self.unlist(answers.get(self.pase_entrada_fields['auto_activacion'])) or '').strip().lower()
        if auto not in ('sí', 'si'):
            return None
        es_hijo = bool(self.unlist(answers.get(self.pase_entrada_fields['url_padre'])))
        nombre = str(self.unlist(answers.get(self.mf['nombre_pase'])) or '').strip()
        if es_hijo and not nombre:
            return 'proceso'
        status = self.access_pass_set_status(answers, requerimientos=requerimientos)
        return 'vencido' if status == 'vencido' else 'activo'

    def access_pass_set_status(self, answers, requerimientos=None):
        """
        Evalua criterios del pase y regresa el status del pase
        Proceso
        Activo
        Vencido
        args:
            answers (json): Objeto de answers
            requerimientos (list): Datos requeridos (fotografia, identificacion) que
                pide la ubicacion del pase. Si no se manda se consulta la
                configuracion del modulo de seguridad. Si la ubicacion no pide
                requerimientos el visitante no tiene nada que complementar y el
                pase puede quedar activo.
        return:
            status (str): String con status
        """
        if requerimientos is None:
            requerimientos = self.get_requerimientos_pase(answers)
        requerimientos = [r.lower() for r in (requerimientos or []) if isinstance(r, str)]
        foto_requerida = 'fotografia' in requerimientos
        identificacion_requerida = 'identificacion' in requerimientos
        #---Si la ubicacion no pide el dato, el visitante no tiene nada que complementar
        foto_ok = not foto_requerida
        id_vista = not identificacion_requerida
        fecha_ok = False
        vista_a_ok = False
        autorizado_ok = False
        status = 'proceso'
        #---Sin nombre no hay pase que activar, ej. acompanantes que el invitado
        #   todavia no ha llenado.
        nombre_pase = answers.get(self.pase_entrada_fields['walkin_nombre'], '')
        nombre_ok = bool(nombre_pase and str(nombre_pase).strip())
        if foto_requerida:
            foto = answers.get(self.pase_entrada_fields['walkin_fotografia'])
            if isinstance(foto, list) and len(foto) > 0:
                foto = foto[0]

            if isinstance(foto, dict):
                if 'file_url' in foto.keys() and foto['file_url']:
                    foto_ok = self.valid_url(foto['file_url'])

        if identificacion_requerida:
            id_vista = answers.get(self.pase_entrada_fields['walkin_identificacion'], [])
            if isinstance(id_vista, list) and len(id_vista) > 0:
                id_vista = id_vista[0]

            if isinstance(id_vista, dict) and id_vista.get('file_url'):
                id_vista = self.valid_url(id_vista['file_url'])
            else:
                id_vista = False

        today = self.get_today_format()
        
        if isinstance(today, datetime):
            today = today.strftime('%Y-%m-%d')
        elif today and isinstance(today, str) and len(today) > 10:
            today = today[:10]

        try:
            val_visita = answers[self.pase_entrada_fields['fecha_desde_visita']]
            if isinstance(val_visita, datetime):
                fecha_desde_visita = val_visita.strftime('%Y-%m-%d')
            else:
                fecha_desde_visita = self.valid_date(val_visita)
                if fecha_desde_visita:
                    if isinstance(fecha_desde_visita, datetime):
                        fecha_desde_visita = fecha_desde_visita.strftime('%Y-%m-%d')
                    elif isinstance(fecha_desde_visita, str) and len(fecha_desde_visita) > 10:
                        fecha_desde_visita = fecha_desde_visita[:10]
        except Exception as e:
            print(f"DEBUG DESDE ERROR: {e}")
            fecha_desde_visita = None

        try:
            val_hasta = answers[self.pase_entrada_fields['fecha_desde_hasta']]
            if isinstance(val_hasta, datetime):
                fecha_desde_hasta = val_hasta.strftime('%Y-%m-%d')
            else:
                fecha_desde_hasta = self.valid_date(val_hasta)
                if fecha_desde_hasta:
                    if isinstance(fecha_desde_hasta, datetime):
                        fecha_desde_hasta = fecha_desde_hasta.strftime('%Y-%m-%d')
                    elif isinstance(fecha_desde_hasta, str) and len(fecha_desde_hasta) > 10:
                        fecha_desde_hasta = fecha_desde_hasta[:10]
        except Exception as e:
            print(f"DEBUG HASTA ERROR: {e}")
            fecha_desde_hasta = None

        if fecha_desde_hasta and today <= fecha_desde_hasta:
            fecha_ok = True
        else:
            print(f"DEBUG FECHA_OK FALSE: today={today}, desde={fecha_desde_visita}, hasta={fecha_desde_hasta}")

        grupo_visitados = answers[self.mf['grupo_visitados']]
        for vista in grupo_visitados:
            if isinstance(vista, int):
                vista_a = grupo_visitados[vista]
            else:
                vista_a = vista
            if vista_a.get(self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID,{}).get(self.mf['nombre_empleado']):
                vista_a_ok = True

            if answers.get(self.pase_entrada_fields['catalago_autorizado_por'],{}).get(self.pase_entrada_fields['autorizado_por']):
                autorizado_ok = True
        print("DEBUG ACCESS_PASS_SET_STATUS criterios:", "nombre_ok=", nombre_ok, "foto_ok=", foto_ok,
              "id_vista=", id_vista, "fecha_ok=", fecha_ok, "vista_a_ok=", vista_a_ok, "autorizado_ok=", autorizado_ok)
        if nombre_ok and foto_ok and id_vista and fecha_ok and vista_a_ok and autorizado_ok:

            status = 'activo'
        elif nombre_ok and foto_ok and id_vista and fecha_ok and vista_a_ok and not autorizado_ok:
            status = 'por_autorizar'
        elif not fecha_ok:
            status = 'vencido'
        return status

    def assign_rondin(self, record_id, user_to_assign):
        if not record_id:
            return self.LKFException({'title': 'Error', 'msg': 'No se proporciono el record_id'})
        if not user_to_assign.get('user_name'):
            return self.LKFException({'title': 'Error', 'msg': 'No se proporciono el usuario a asignar'})

        answers = {}
        answers[self.USUARIOS_OBJ_ID] = {
            self.mf['nombre_usuario']: user_to_assign.get('user_name', ''),
            self.mf['id_usuario']: [user_to_assign.get('user_id')],
            self.mf['email_visita_a']: [user_to_assign.get('user_email')]
        }

        if answers:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=[record_id,])
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                return res
            else:
                return res
        return False

    def assign_unassigned_rondines_on_checkin(self, location, roles, user_id, user_name, user_email=''):
        """
        Al iniciar turno, asigna al guardia los rondines que estan programados
        para alguno de sus roles en esa ubicacion y que todavia no tienen usuario
        (nacieron sin guardia activo, ver get_and_set_user en bitacora_rondines.py).
        No se limita por fecha: un rondin pendiente de dias anteriores tambien se
        asigna; si ya no debe hacerse, tiene que estar en 'cerrado'.

        Nunca interrumpe el check-in: cualquier error se imprime y se regresa [].

        Args:
            location (str): Ubicacion de la caseta.
            roles (list): Roles (str) con los que el guardia inicio turno.
            user_id (int): Id del guardia que hizo check-in.
            user_name (str): Nombre del guardia.
            user_email (str, optional): Email del guardia.

        Returns:
            list: Ids de los rondines asignados.
        """
        roles = [rol for rol in (roles or []) if isinstance(rol, str) and rol]
        if not roles or not location:
            return []
        try:
            query = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_RONDINES,
                    f"answers.{self.f['estatus_del_recorrido']}": 'programado',
                    #! Los de grupo quedan sin usuario hasta que alguien los inicia (claim_rondin).
                    f"answers.{self.rondin_keys['tipo_asignacion']}": {"$ne": 'grupo'},
                    f"answers.{self.CONFIGURACION_RECORRIDOS_OBJ_ID}.{self.Location.f['location']}": location,
                    f"answers.{self.f['grupo_roles']}.{self.ROL_CATALOG_OBJ_ID}.{self.f['rol']}": {"$in": roles},
                    #! Sin usuario: no existe, es null o viene vacio.
                    f"answers.{self.USUARIOS_OBJ_ID}.{self.mf['id_usuario']}": {"$in": [None, [], ['']]},
                }},
                {'$project': {'_id': 1}},
            ]
            record_ids = [str(rondin['_id']) for rondin in self.format_cr(self.cr.aggregate(query))]
            if not record_ids:
                return []
            answers = {
                self.USUARIOS_OBJ_ID: {
                    self.mf['nombre_usuario']: user_name,
                    self.mf['id_usuario']: [user_id],
                    self.mf['email_visita_a']: [user_email],
                }
            }
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=record_ids)
            if res.get('status_code') in [200, 201, 202]:
                return record_ids
            print(f"No se pudieron asignar los rondines {record_ids} a user_id={user_id}: {res}")
        except Exception as e:
            print(f"Error al asignar rondines pendientes en check-in de user_id={user_id}: {e}")
        return []

    def assets_access_pass(self, location):
        """
        Regresa diccionario con las areas, personas que puede visitar en esa ubicacion y los perfiles

        args:
            location (str|list): Nombre de la ubicacion

        returns:
            {
            Areas:[ lista de areas ],
            Vistia_a:[ lista de personas ]
            Perfiles:[ lista de prefiles ]
            }
        """
        ### Areas
        try:
            areas = self.get_areas_by_location(location)
        except:
            areas = []
        ### Aquien Visita
        try:
            visita_a =  self.Employee.get_users_by_location_area(location_name=location)
            visita_a = [x['name'] for x in visita_a if x.get('name')]
        except:
            visita_a = []
        ### Perfiles de accesos
        # try:
        #     perfiles = self.get_pefiles_walkin(location)
        # except:
        #     perfiles = []
        try:
            config_modulo = self.get_config_modulo_seguridad(location)
            requerimientos = config_modulo.get('requerimientos',[])
            envios = config_modulo.get('envios',[])
            perfiles = config_modulo.get('tipos',[])
        except:
            perfiles = []
            envios = []
            requerimientos = []
        res = {
            'Areas': areas,
            'Visita_a': visita_a,
            'Perfiles': perfiles,
            'requerimientos': requerimientos,
            'envios':envios,
            'Perfiles':perfiles

        }
        return res

    def assing_gafete(self, data_gafete, id_bitacora, tipo_movimiento):
        answers={}
        answers_return={}
        for key, value in data_gafete.items():
            if key == "gafete_id":
                answers[self.GAFETES_CAT_OBJ_ID] = {self.gafetes_fields['gafete_id']:data_gafete.get('gafete_id')}
                # answers_return[self.GAFETES_CAT_OBJ_ID] = {self.gafetes_fields['gafete_id']:""}
            elif key == "locker_id":
                answers[self.LOCKERS_CAT_OBJ_ID] = {self.mf['locker_id']:data_gafete.get('locker_id')}
                # answers_return[self.LOCKERS_CAT_OBJ_ID] = {self.mf['locker_id']:""}

            if  key == 'ubicacion' or key == 'area':
                if data_gafete['ubicacion'] and not data_gafete['area']:
                    answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]={self.f['location']:data_gafete.get('ubicacion')}
                    # answers_return[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]={self.f['location']:data_gafete.get('ubicacion')}
                elif data_gafete['area'] and not data_gafete['ubicacion']:
                    answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]={self.f['area']:data_gafete.get('area', "")}
                    # answers_return[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]={self.f['area']:data_gafete.get('area', "")}
                elif data_gafete['area'] and data_gafete['ubicacion']:
                    answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID] = {self.f['location']:data_gafete.get('ubicacion'),self.f['area']:data_gafete.get('area', "")}
                    # answers_return[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID] = {self.f['location']:data_gafete.get('ubicacion'),self.f['area']:data_gafete.get('area', "")}
            elif key == "status_gafete":
                answers[self.mf['status_gafete']]=data_gafete.get('status_gafete')
                # answers_return[self.mf['status_gafete']]=data_gafete.get('status_gafete')
            elif key == "documento":
                answers[self.mf['documento']] = data_gafete.get('documento')
                # answers_return[self.mf['documento']] = data_gafete.get('documento')
        if answers or answers_return:
            # ans={}
            # if tipo_movimiento=="salida":
            #     ans=answers_return
            # else:
            #     ans=answers
            res= self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_ACCESOS, record_id=[id_bitacora])
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                answers[self.mf['tipo_registro']] = tipo_movimiento.lower()
                res_gaf = self.update_gafet_status(answers)
                if res_gaf.get('status_code') == 201 or res_gaf.get('status_code') == 202:
                    return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def delete_article_concessioned(self, folio):
        list_records = []
        if len(folio) > 0:
            for element in folio:
                response = self.get_record_by_folio(element, self.CONCESSIONED_ARTICULOS, select_columns={'_id':1,})
                if response.get('_id'):
                    list_records.append("/api/infosync/form_answer/"+str(response['_id'])+"/")
                else:
                    self.LKFException('No se encontro el folio correspondiente')
        else:
            self.LKFException('Lista de folios vacia, ingrese folio')

        if len(list_records) > 0:
            return self.check_status_code(self.lkf_api.patch_record_list({"deleted_objects": list_records,}))
        else:
            self.LKFException('No se encontro los folios correspondiente')

    def delete_article_lost(self, folio):
        list_records = []
        if len(folio) > 0:
            for element in folio:
                response = self.get_record_by_folio(element, self.BITACORA_OBJETOS_PERDIDOS, select_columns={'_id':1,})
                if response.get('_id'):
                    list_records.append("/api/infosync/form_answer/"+str(response['_id'])+"/")
                else:
                    self.LKFException('No se encontro el folio correspondiente')
        else:
            self.LKFException('Lista de folios vacia, ingrese folio')

        if len(list_records) > 0:
            return self.check_status_code(self.lkf_api.patch_record_list({"deleted_objects": list_records,}))
        else:
            self.LKFException('No se encontro los folios correspondiente')

    def delete_failure(self, folio):
        list_records = []
        if len(folio) > 0:
            for element in folio:
                response = self.get_record_by_folio(element, self.BITACORA_FALLAS, select_columns={'_id':1,})
                if response.get('_id'):
                    list_records.append("/api/infosync/form_answer/"+str(response['_id'])+"/")
                else:
                    self.LKFException('No se encontro el folio correspondiente')
        else:
            self.LKFException('Lista de folios vacia, ingrese folio')

        if len(list_records) > 0:
            return self.check_status_code(self.lkf_api.patch_record_list({"deleted_objects": list_records,}))
        else:
            self.LKFException('No se encontro los folios correspondiente')

    def can_delete_records(self, form_id):
        # Mismo criterio que Linkaform: el dueño de la cuenta siempre puede borrar;
        # los demás, solo si la forma está compartida con "Borrar registros".
        user_id = self.user.get('user_id') or self.user.get('id')
        parent_id = self.user.get('parent_id') or self.account_id
        if not user_id or str(user_id) == str(parent_id):
            return True
        response = self.lkf_api.get_form_users(form_id, format_response=False, jwt_settings_key='APIKEY_JWT_KEY')
        for user in response.get('data') or []:
            if str(user.get('id')) == str(user_id):
                return bool(user.get('can_delete_records'))
        return False

    def get_incidence_permissions(self):
        return {'can_delete': self.can_delete_records(self.BITACORA_INCIDENCIAS)}

    def delete_incidence(self, folio):
        if not self.can_delete_records(self.BITACORA_INCIDENCIAS):
            self.LKFException({'title': 'Sin permiso', 'msg': 'No tienes permiso para eliminar incidencias'})
        list_records = []
        if len(folio) > 0:
            for element in folio:
                response = self.get_record_by_folio(element, self.BITACORA_INCIDENCIAS, select_columns={'_id':1,})
                if response.get('_id'):
                    list_records.append("/api/infosync/form_answer/"+str(response['_id'])+"/")
                else:
                    self.LKFException('No se encontro el folio correspondiente')
        else:
            self.LKFException('Lista de folios vacia, ingrese folio')

        if len(list_records) > 0:
            return self.check_status_code(self.lkf_api.patch_record_list({"deleted_objects": list_records,}))
        else:
            self.LKFException('No se encontro los folios correspondiente')

    def delete_notes(self, folio):
        list_records = []
        if len(folio) > 0:
            for element in folio:
                response = self.get_record_by_folio(element, self.ACCESOS_NOTAS, select_columns={'_id':1,})
                if response.get('_id'):
                    list_records.append("/api/infosync/form_answer/"+str(response['_id'])+"/")
                else:
                    self.LKFException('No se encontro el folio correspondiente')
        else:
            self.LKFException('Lista de folios vacia, ingrese folio')

        if len(list_records) > 0:
            return self.check_status_code(self.lkf_api.patch_record_list({"deleted_objects": list_records,}))
        else:
            self.LKFException('No se encontro los folios correspondiente')

    def deliver_badge(self, folio):
        answers = {
            self.gafetes_fields['status_gafete']:'recibir_gafete',
        }
        if folio:
            return self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_GAFETES_LOCKERS, folios=[folio])
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def delete_paquete(self, folio):
        print("del", folio)

    def do_access(self, qr_code, location, area, data):
        '''
        Valida pase de entrada y crea registro de entrada al pase
        '''
        access_pass = self.get_detail_access_pass(qr_code)
        if not qr_code and not location and not area:
            return False
        total_entradas = self.get_count_ingresos(qr_code)

        diasDisponibles = access_pass.get("limitado_a_dias", [])
        dias_semana = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        tz = pytz.timezone("America/Mexico_City")
        hoy = datetime.now(tz)
        dia_semana = hoy.weekday()
        nombre_dia = dias_semana[dia_semana]
        if access_pass.get('estatus',"") == 'cancelado':
            self.LKFException({'msg':"El pase esta cancelado, edita la información o genera uno nuevo.","title":'Revisa la Configuración'})
        elif access_pass.get('estatus',"") == 'vencido':
            self.LKFException({'msg':"El pase esta vencido, edita la información o genera uno nuevo.","title":'Revisa la Configuración'})
        elif access_pass.get('estatus', '') == 'proceso':
            self.LKFException({'msg':"El pase no se ha sido completado aun, informa al usuario que debe completarlo primero.","title":'Requisitos faltantes'})

        if diasDisponibles:
            if nombre_dia not in diasDisponibles:
                dias_capitalizados = [dia.capitalize() for dia in diasDisponibles]

                if len(dias_capitalizados) > 1:
                    dias_formateados = ', '.join(dias_capitalizados[:-1]) + ' y ' + dias_capitalizados[-1]
                else:
                    dias_formateados = dias_capitalizados[0]

                self.LKFException({
                        'msg': f"Este pase no te permite ingresar hoy {nombre_dia.capitalize()}. Solo tiene acceso los siguientes dias: {dias_formateados}",
                        "title":'Aviso'
                    })

        if self._pase_alcanzo_limite_entradas(total_entradas, access_pass.get('limite_de_acceso')):
            self.LKFException({'msg':"Se ha completado el limite de entradas disponibles para este pase, edita el pase o crea uno nuevo.","title":'Revisa la Configuración'})

        timezone = pytz.timezone(self.user.get('timezone', 'America/Mexico_City'))
        fecha_actual = datetime.now(timezone).replace(microsecond=0)
        fecha_caducidad = access_pass.get('fecha_de_caducidad')
        fecha_obj_caducidad = datetime.strptime(fecha_caducidad, "%Y-%m-%d %H:%M:%S")
        fecha_caducidad = timezone.localize(fecha_obj_caducidad)

        # Se agrega 1 hora como margen de tolerancia
        fecha_caducidad_con_margen = fecha_caducidad + timedelta(hours=1)

        if fecha_caducidad_con_margen < fecha_actual:
            self.LKFException({'msg':"El pase esta vencido, ya paso su fecha de vigencia.","title":'Advertencia'})

        # Casetas multiubicación: el pase vale si incluye cualquiera de las ubicaciones de la
        # caseta, y la entrada se registra en la que coincidió (la base gana si también está).
        booth_locations = self.get_booth_locations(area, location)
        location = next((loc for loc in booth_locations if loc in access_pass.get("ubicacion", [])), location)

        # Validación de tolerancia de entrada para pases de fecha fija y para
        # pases de rango con hora de entrada (la cita es cada dia a esa hora)
        fecha_visita = access_pass.get('fecha_de_expedicion')
        if fecha_visita:
            tipo_visita = access_pass.get('tipo_visita_pase', '')
            hora_entrada_pase = str(access_pass.get('hora_entrada_pase') or '')[:8]
            rango_con_hora = tipo_visita == 'rango_de_fechas' and bool(hora_entrada_pase)
            if rango_con_hora:
                if len(hora_entrada_pase) == 5:
                    hora_entrada_pase += ':00'
                fecha_visita = f"{fecha_actual.strftime('%Y-%m-%d')} {hora_entrada_pase}"
            if tipo_visita == 'fecha_fija' or rango_con_hora:
                config_accesos = self.get_config_accesos()
                grupo_requisitos = config_accesos.get('requisitos', [])

                tolerancia_entrada_previa = None
                tolerancia_entrada_posterior = None
                for req in grupo_requisitos:
                    if location in req.get('ubicacion', []):
                        tolerancia_entrada_previa = req.get('tolerancia_de_entrada_previa')
                        tolerancia_entrada_posterior = req.get('tolerancia_de_entrada_posterior')
                        break

                DEFAULT_TOLERANCIA = 15
                usar_default_previa    = tolerancia_entrada_previa    in (None, '', 'None')
                usar_default_posterior = tolerancia_entrada_posterior in (None, '', 'None')
                tolerancia_entrada_previa    = DEFAULT_TOLERANCIA if usar_default_previa    else int(tolerancia_entrada_previa)
                tolerancia_entrada_posterior = DEFAULT_TOLERANCIA if usar_default_posterior else int(tolerancia_entrada_posterior)

                fecha_obj_visita = datetime.strptime(fecha_visita, "%Y-%m-%d %H:%M:%S")
                fecha_visita_tz = timezone.localize(fecha_obj_visita)
                fecha_inicio = fecha_visita_tz - timedelta(minutes=tolerancia_entrada_previa)
                fecha_fin    = fecha_visita_tz + timedelta(minutes=tolerancia_entrada_posterior)
                tz_nombre = fecha_actual.strftime('%Z')

                if fecha_actual < fecha_inicio:
                    self.LKFException({
                        'msg': f"Aún no es hora de entrada. Tu acceso estará disponible a partir de las {fecha_inicio.strftime('%Y-%m-%d %H:%M:%S')} {tz_nombre} ({tolerancia_entrada_previa} minutos antes de tu cita{', tiempo por defecto' if usar_default_previa else ''}).",
                        "title": 'Aviso'
                    })
                if fecha_actual > fecha_fin:
                    self.LKFException({
                        'msg': f"El tiempo de tolerancia ha expirado. Tu cita era a las {fecha_visita} {tz_nombre} con una tolerancia posterior de {tolerancia_entrada_posterior} minutos{' (tiempo por defecto)' if usar_default_posterior else ''}.",
                        "title": 'Acceso Denegado'
                    })

        if location not in access_pass.get("ubicacion",[]):
            ubicaciones_caseta = ', '.join(booth_locations) if len(booth_locations) > 1 else location
            msg = f"La ubicación {ubicaciones_caseta}, no se encuentra en el pase. Pase valido para las siguientes ubicaciones: {access_pass.get('ubicacion',[])}."
            self.LKFException({'msg':msg,"title":'Revisa la Configuración'})

        if self.validate_access_pass_location(qr_code, location):
            self.LKFException("En usuario ya se encuentra dentro de una ubicacion")
        val_certificados = self.validate_certificados(qr_code, location)


        pass_dates = self.validate_pass_dates(access_pass)
        comentario_pase =  data.get('comentario_pase',[])
        if comentario_pase:
            values = {self.pase_entrada_fields['grupo_instrucciones_pase']:{
                -1:{
                self.pase_entrada_fields['comentario_pase']:comentario_pase,
                self.mf['tipo_de_comentario']:'caseta'
                }
            }
            }
            # self.update_pase_entrada(values, record_id=[str(access_pass['_id']),])

        selected_passes = data.get('selected_passes', [])
        if selected_passes:
            return self._do_access_grupo(access_pass, qr_code, location, area, data, selected_passes)

        res = self._do_access(access_pass, location, area, data)
        if not self._acceso_guardado(res):
            self.LKFException({'title': 'Error al registrar el acceso', 'msg': self._error_bitacora(res)})
        return res

    def _answers_vehiculos(self, vehiculos):
        """Vehiculos en formato de la bitacora (grupo_vehiculos)."""
        list_vehiculos = []
        for item in vehiculos or []:
            if item:
                list_vehiculos.append({
                    self.TIPO_DE_VEHICULO_OBJ_ID:{
                        self.mf['tipo_vehiculo']:item.get('tipo',''),
                        self.mf['marca_vehiculo']:item.get('marca',''),
                        self.mf['modelo_vehiculo']:item.get('modelo',''),
                    },
                    self.ESTADO_OBJ_ID:{
                        self.mf['nombre_estado']:item.get('estado',''),
                    },
                    self.mf['placas_vehiculo']:item.get('placas',''),
                    self.mf['color_vehiculo']:item.get('color',''),
                    self.mf['foto_vehiculo']:item.get('foto_vehiculo',[])
                })
        return list_vehiculos

    def _answers_equipos(self, equipos):
        """Equipos en formato de la bitacora (grupo_equipos)."""
        list_equipos = []
        for item in equipos or []:
            if item:
                tipo, nombre = self._tipo_equipo_bitacora(item.get('tipo', ''), item.get('nombre', ''))
                list_equipos.append({
                    self.mf['tipo_equipo']:tipo,
                    self.mf['nombre_articulo']:nombre,
                    self.mf['marca_articulo']:item.get('marca',''),
                    self.mf['modelo_articulo']:item.get('modelo',''),
                    self.mf['color_articulo']:item.get('color',''),
                    self.mf['numero_serie']:item.get('serie',''),
                    self.mf['foto_equipo']:item.get('foto_equipo',[])
                })
        return list_equipos

    def _data_acompanante(self, data, companion_pass):
        """
        Datos de acceso para un acompanante: comparte ubicacion, comentarios y
        visita con el titular, pero el equipo y vehiculo son los de su propio pase.
        """
        data_acompanante = dict(data)
        data_acompanante['equipo'] = self.format_equipos_simple(companion_pass.get('grupo_equipos') or [])
        data_acompanante['vehiculo'] = self.format_vehiculos_simple(companion_pass.get('grupo_vehiculos') or [])
        return data_acompanante

    # Opciones del radio "Tipo de equipo" en la Bitacora de entradas y salidas.
    # En el Pase de entrada el tipo es un catalogo opcional, asi que puede venir
    # vacio o con un valor que el radio no acepta.
    TIPOS_EQUIPO_BITACORA = ('herramienta', 'computo', 'tablet', 'otra')
    # Tipos del catálogo de la cuenta que equivalen a una opción del radio de la bitácora.
    SINONIMOS_TIPO_EQUIPO_BITACORA = {
        'computadora': 'computo', 'laptop': 'computo', 'lap_top': 'computo', 'pc': 'computo',
        'computadora_portatil': 'computo', 'herramientas': 'herramienta', 'ipad': 'tablet',
    }

    def _tipo_equipo_pase(self, tipo):
        """
        Tipo de equipo para el grupo Equipo del PASE: es un catalog-select del catálogo
        de tipos de equipo, se guarda tal cual viene del catálogo (no en minúsculas).
        """
        tipo = (tipo or '').strip()
        return {self.TIPO_DE_EQUIPO_OBJ_ID: {self.mf['tipo_equipo_pase']: tipo}} if tipo else {}

    def _answers_vehiculos_pase(self, vehiculos):
        """
        Grupo repetitivo de vehiculos del PASE (no el de bitacora, ver
        _answers_vehiculos). Acepta las llaves del front (tipo, marca, ...) o las
        largas (tipo_vehiculo, marca_vehiculo, ...). Lo usan create_access_pass y
        update_pass.
        """
        grupo = []
        for item in vehiculos or []:
            grupo.append({
                self.TIPO_DE_VEHICULO_OBJ_ID: {
                    self.mf['tipo_vehiculo']: item.get('tipo', item.get('tipo_vehiculo', '')),
                    self.mf['marca_vehiculo']: item.get('marca', item.get('marca_vehiculo', '')),
                    self.mf['modelo_vehiculo']: item.get('modelo', item.get('modelo_vehiculo', '')),
                },
                self.ESTADO_OBJ_ID: {
                    self.mf['nombre_estado']: item.get('estado', item.get('nombre_estado', '')),
                },
                self.mf['placas_vehiculo']: item.get('placas', item.get('placas_vehiculo', '')),
                self.mf['color_vehiculo']: item.get('color', item.get('color_vehiculo', '')),
                self.f['foto_vehiculo']: item.get('foto_vehiculo', ''),
            })
        return grupo

    def _answers_equipos_pase(self, equipos):
        """
        Grupo repetitivo de equipos del PASE (no el de bitacora, ver
        _answers_equipos): el tipo va al catalogo de tipos de equipo
        (_tipo_equipo_pase). Lo usan create_access_pass y update_pass.
        """
        grupo = []
        for item in equipos or []:
            grupo.append({
                **self._tipo_equipo_pase(item.get('tipo', item.get('tipo_equipo', ''))),
                self.mf['nombre_articulo']: item.get('nombre', item.get('nombre_articulo', '')),
                self.mf['marca_articulo']: item.get('marca', item.get('marca_articulo', '')),
                self.mf['numero_serie']: item.get('serie', item.get('numero_serie', '')),
                self.mf['color_articulo']: item.get('color', item.get('color_articulo', '')),
                self.mf['modelo_articulo']: item.get('modelo', item.get('modelo_articulo', '')),
                self.f['foto_equipo']: item.get('foto_equipo', ''),
            })
        return grupo

    def _tipo_equipo_de_pase(self, equipo):
        """Lee el tipo de un equipo del pase: catálogo nuevo o el campo viejo de bitácora."""
        cat = equipo.get(self.TIPO_DE_EQUIPO_OBJ_ID) or {}
        tipo = cat.get(self.mf['tipo_equipo_pase']) if isinstance(cat, dict) else None
        return tipo or equipo.get('tipo_equipo_pase') or equipo.get(self.mf['tipo_equipo'], '')

    def _tipo_equipo_bitacora(self, tipo, nombre):
        """
        Regresa (tipo, nombre) validos para la bitacora: si el tipo del pase no es
        una opcion del radio se usa 'otra' y el tipo original se conserva en el
        nombre del articulo si este viene vacio.
        """
        tipo = (tipo or '').strip()
        slug = unicodedata.normalize('NFKD', tipo).encode('ascii', 'ignore').decode('ascii')
        slug = slug.lower().replace(' ', '_')
        slug = self.SINONIMOS_TIPO_EQUIPO_BITACORA.get(slug, slug)
        if slug in self.TIPOS_EQUIPO_BITACORA:
            return slug, nombre
        return 'otra', nombre or tipo

    def _acceso_guardado(self, response):
        return isinstance(response, dict) and response.get('status_code') in (200, 201)

    def _error_bitacora(self, response):
        """
        Convierte la respuesta de error de post_forms_answers en texto legible,
        ej. 'Equipo > Tipo de equipo: Este campo es requerido'.
        """
        errores = []

        def recorrer(nodo, ruta):
            if not isinstance(nodo, dict):
                return
            label = nodo.get('label')
            msgs = nodo.get('msg')
            if label and msgs:
                errores.append(f"{' > '.join(ruta + [label])}: {', '.join(msgs)}")
            grupo = nodo.get('group', {})
            ruta_hijos = ruta + [grupo['label']] if isinstance(grupo, dict) and grupo.get('label') else ruta
            for k, v in nodo.items():
                if k not in ('group', 'msg', 'label', 'error'):
                    recorrer(v, ruta_hijos)

        recorrer((response or {}).get('json') or {}, [])
        if errores:
            return '; '.join(errores)
        return f"No se pudo guardar el registro (status {(response or {}).get('status_code')})"

    def _pase_alcanzo_limite_entradas(self, total_entradas, limite_acceso):
        '''
        El conteo de entradas es individual por qr_code, así que esta validación
        se corre por cada pase (principal y acompañantes) aunque el resto de las
        validaciones de do_access solo se hagan una vez sobre el pase principal.
        '''
        if len(total_entradas) > 0 and limite_acceso and int(limite_acceso) > 0:
            return total_entradas['total_records'] >= int(limite_acceso)
        return False

    def _do_access_grupo(self, access_pass, qr_code, location, area, data, selected_passes):
        '''
        Da acceso en paralelo al pase principal (ya validado en do_access) junto
        con los pases acompañantes seleccionados en un pase grupal. El resto de
        las validaciones (estatus, dias, fecha de caducidad, ubicación, tolerancia)
        se comparten entre todos los pases del grupo y no se repiten aquí; solo se
        revisa el límite de entradas de cada acompañante, ya que ese conteo es
        propio de cada qr_code. Un acompañante que no pase esa validación se omite
        y se reporta como error, sin afectar al resto del grupo.
        '''
        pases_a_procesar = [(str(qr_code), access_pass, data)]
        resultados = []
        qr_codes_vistos = {str(qr_code)}

        for companion in selected_passes:
            companion_qr = companion.get('id') if isinstance(companion, dict) else companion
            companion_qr = str(companion_qr)
            if companion_qr in qr_codes_vistos:
                continue
            qr_codes_vistos.add(companion_qr)
            try:
                companion_pass = self.get_detail_access_pass(companion_qr)
            except Exception as e:
                resultados.append({'qr_code': companion_qr, 'status': 'error', 'msg': f'No se encontro el pase: {e}'})
                continue
            total_entradas_companion = self.get_count_ingresos(companion_qr)
            if self._pase_alcanzo_limite_entradas(total_entradas_companion, companion_pass.get('limite_de_acceso')):
                resultados.append({'qr_code': companion_qr, 'status': 'error', 'msg': 'Se ha completado el limite de entradas disponibles para este pase.'})
                continue
            pases_a_procesar.append((companion_qr, companion_pass, self._data_acompanante(data, companion_pass)))

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(self._do_access, pase, location, area, data_pase): qr
                for qr, pase, data_pase in pases_a_procesar
            }
            for future in as_completed(futures):
                qr = futures[future]
                try:
                    response = future.result()
                    if self._acceso_guardado(response):
                        resultados.append({'qr_code': qr, 'status': 'success', 'response': response})
                    else:
                        resultados.append({'qr_code': qr, 'status': 'error', 'msg': self._error_bitacora(response), 'response': response})
                except Exception as e:
                    resultados.append({'qr_code': qr, 'status': 'error', 'msg': str(e)})

        return {'accesos': resultados}

    def parse_geolocation(self, geolocation=None):
        """
        Normaliza la ubicacion que manda el cliente a [lat, long], el orden que usa
        Linkaform en la metadata del registro. Acepta {lat, long}, {latitude, longitude}
        o [lat, long]. Regresa None si no llega o si es 0,0 (la app lo manda cuando el
        telefono no tiene ubicacion); asi no se pisa la metadata con un punto falso.
        """
        if isinstance(geolocation, dict):
            lat = geolocation.get('lat', geolocation.get('latitude'))
            lng = geolocation.get('long', geolocation.get('lng', geolocation.get('longitude')))
        elif isinstance(geolocation, (list, tuple)) and len(geolocation) == 2:
            lat, lng = geolocation
        else:
            return None
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            return None
        if (lat == 0 and lng == 0) or not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            return None
        return [lat, lng]

    def do_attendance(self, asistencia_answers, geolocation=None):
        metadata = self.lkf_api.get_metadata(form_id=self.REGISTRO_ASISTENCIA)
        geolocation = self.parse_geolocation(geolocation)
        if geolocation:
            metadata['geolocation'] = geolocation
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": 'Accesos',
                    "Process": 'Inicio de turno',
                    "Action": 'asistencia',
                    "File": 'accesos/app.py',
                }
            },
        })
        metadata.update({'answers':asistencia_answers})
        #! Se registra la asistencia.
        response = self.lkf_api.post_forms_answers(metadata)
        if response.get('status_code') in [200, 201, 202]:
            return True
        else:
            return self.LKFException({'title': 'Error en registro de asistencia', 'msg': {'response': response}})

    def require_active_employee(self, user_id, user_name=''):
        """
        Solo un empleado activo puede iniciar turno o marcar asistencia, con la caseta
        abierta o cerrada. El check-out NO usa esta validacion: cerrar un turno no debe
        depender de que el empleado siga activo.

        Args:
            user_id (int): Usuario del JWT que intenta iniciar turno.
            user_name (str, optional): Nombre, solo para el mensaje.

        Returns:
            dict: El empleado activo (LKFException si no existe).
        """
        employee = self.get_employee_data(user_id=user_id, get_one=True)
        if not employee:
            msg = f"El usuario {user_name or user_id} no tiene un empleado activo, por lo que no puede iniciar turno ni marcar asistencia."
            self.LKFException({'title': 'Advertencia', 'msg': msg})
        return employee

    def get_record_timezone(self, record_id):
        """
        Zona horaria con la que se creo un registro (metadato `timezone`). Al editar un
        registro se respeta esa zona para no provocar saltos aparentes en el tiempo; si el
        registro no la trae se usa la del JWT.
        """
        record = self.get_record_by_id(record_id) if record_id else {}
        return (record or {}).get('timezone') or self.timezone or 'America/Monterrey'

    def close_guards_attendance(self, user_ids, location, area, fotografia=[], photo_user_id=None):
        """
        Cierra el registro de asistencia abierto de cada guardia en user_ids (se busca por
        created_by_id). La foto de cierre solo se pone en el registro de photo_user_id.

        Returns:
            str: 'Correcto', o 'Error' si alguno no se pudo actualizar.
        """
        status = 'Correcto'
        for uid in user_ids:
            record_id = self.search_guard_asistance(location, area, uid)
            if not record_id:
                continue
            asistencia_answers = {self.checkin_fields['checkin_type']: 'cerrar_turno'}
            if uid == photo_user_id:
                asistencia_answers[self.f['foto_cierre_turno']] = fotografia
            res = self.lkf_api.patch_multi_record(answers=asistencia_answers, form_id=self.REGISTRO_ASISTENCIA, record_id=record_id)
            if res.get('status_code') not in [200, 201, 202]:
                status = 'Error'
        return status

    def do_checkin(self, location, area, employee_list=[], fotografia=[], check_in_manual={}, nombre_suplente="", checkin_id="", roles=[], geolocation=None):
        """
        Se encarga de hacer el check in de un guardia.

        Args:
            location (str): Ubicacion de la caseta.
            area (str): Area de la caseta.
            employee_list (list, optional): Lista de guardias a checkear. Defaults to [].
            fotografia (list, optional): Lista de fotos para el check in. Defaults to [].
            check_in_manual (dict, optional): Datos del check in manual. Defaults to {}.
            nombre_suplente (str, optional): Nombre del suplente. Defaults to "".
            checkin_id (str, optional): ID del check in. Defaults to "".
            geolocation (dict|list, optional): Ubicacion del dispositivo. Si no llega se
                toma del payload del script (data.geolocation), para no tener que tocar
                script_turnos.py en cada rama de cuenta.

        Returns:
            dict: Resultado del check in.
        """
        if geolocation is None:
            payload = getattr(self, 'data', None)
            payload = payload.get('data') if isinstance(payload, dict) else None
            geolocation = payload.get('geolocation') if isinstance(payload, dict) else None
        geolocation = self.parse_geolocation(geolocation)

        #! Se verifica si la caseta esta abierta.
        is_caseta_open = self.is_boot_available(location, area)
        user_id = self.user.get('user_id')
        user = self.lkf_api.get_user_by_id(user_id)
        user_name = user.get('name', '')

        #! Solo un empleado activo puede iniciar turno (caseta abierta o cerrada).
        employee = self.require_active_employee(user_id, user_name)

        #! Roles normales (catalogo, hardcode o localStorage) se aceptan tal
        #! cual, sin validar, para no romper check-in en cuentas/usuarios que
        #! aun no capturan el grupo "Roles" de configuracion_areas_y_empleados.
        #! Solo se valida lo que huela a rol de administracion: eso unicamente
        #! se acepta si esta realmente asignado al usuario en esa forma.
        if roles:
            roles_admin_solicitados = [rol for rol in roles if re.search('admin', rol, re.IGNORECASE)]
            if roles_admin_solicitados:
                roles_permitidos = self.get_roles_usuario(user_id)
                roles_admin_rechazados = [rol for rol in roles_admin_solicitados if rol not in roles_permitidos]
                if roles_admin_rechazados:
                    print(f"Roles administrativos rechazados para user_id {user_id}: {roles_admin_rechazados}")
                roles = [rol for rol in roles if rol not in roles_admin_rechazados]

        #! Si is_boot_available no encontró el registro abierto (ej. condición de carrera),
        #! se hace una búsqueda explícita por estado abierto como salvaguarda.
        if not is_caseta_open:
            open_record = self.get_open_checkin(location, area)
            if open_record:
                is_caseta_open = True
                checkin_id = open_record.get('_id', open_record.get('id', checkin_id))

        #! Si la caseta esta abierta se actualizan los guardias solamente.
        if is_caseta_open:
            res = self.update_guards_checkin([{'user_id': user_id, 'name': user_name}], self.last_check_in.get('_id',''), location, area, user, nombre_suplente, fotografia, roles, geolocation=geolocation)
            format_res = self.unlist(res)
            if format_res.get('status_code') in [200, 201, 202]:
                #! Rondines de su rol que quedaron sin guardia se asignan a quien acaba de entrar.
                self.assign_unassigned_rondines_on_checkin(location, roles, user_id, user_name, self.user.get('email', ''))
                return format_res
            else:
                self.LKFException({'title': 'Error al hacer check-in', 'msg': format_res.get('json')})

        #! Se hace una lista de los ids de los guardias, el usuario actual y la lista de guardias por parametro.
        user_ids = [user_id] + [x['user_id'] for x in employee_list]
        #! Se obtienen los guardias por ubicacion y area.
        boot_config = self.get_users_by_location_area(
            location_name=location,
            area_name=area,
            user_id=user_ids)

        #! Si el guardia no tiene configurada la caseta actual arroja Exception.
        if not boot_config:
            msg = f"El usuario no puede hacer check-in en la caseta: {area} - {location}."
            msg += f"Por favor verifica la configuracion."
            return self.LKFException({'title': 'Advertencia', 'msg': msg})
        else:
            #! Se hace una lista de los ids de los guardias permitidos.
            allowed_users = [x['user_id'] for x in boot_config]
            common_values = list(set(user_ids) & set(allowed_users))
            not_allowed = [user_id for user_id in user_ids if user_id not in common_values]

        #! Si hay algun guardia que no tiene permiso para hacer check-in arroja Exception.
        if not_allowed:
            msg = f"Usuarios con ids {not_allowed}. "
            msg += f"No tienen permitido hacer check-in en esta caseta: {area} - {location}."
            return self.LKFException({'title': 'Advertencia', 'msg': msg})

        #! Si alguno de los guardias ya tiene un check-in abierto arroja Exception.
        validate_status = self.get_employee_checkin_status(user_ids)
        not_allowed = [user_id for user_id, user_data in validate_status.items() if user_data.get('status') == 'in']
        if not_allowed:
            msg = f"El usuario(s) con id(s) {not_allowed}. Se encuentran actualmente registrados en otra caseta."
            msg += f" Es necesario hacer check-out de cualquier caseta antes de querer entrar a una nueva."
            return self.LKFException({'title': 'Advertencia', 'msg': msg})

        #! El empleado activo ya se valido al inicio; la hora usa la zona horaria del JWT.
        user_data = self.lkf_api.get_user_by_id(user_id)
        timezone = self.timezone or 'America/Monterrey'
        employee['timezone'] = timezone
        employee['name'] = employee['worker_name']
        employee['position'] = self.chife_guard
        employee['nombre_suplente'] = nombre_suplente
        data = self.lkf_api.get_metadata(self.CHECKIN_CASETAS)
        if geolocation:
            data['geolocation'] = geolocation
        now_datetime = self.today_str(timezone, date_format='datetime')

        #! Se obtiene la informacion formateada para hacer el check in.
        checkin = self.checkin_data(employee, location, area, 'in', now_datetime)
        employee_list.insert(0, employee)
        checkin = self.check_in_out_employees('in', now_datetime, checkin=checkin, employee_list=employee_list)
        checkin[self.f['configuracion_de_accesos']] = self.get_booth_config(location)

      

        #! Se actualiza el check in con la informacion faltante.
        data.update({
                'properties': {
                    "device_properties":{
                        "system": "Modulo Accesos",
                        "process": 'Checkin-Checkout',
                        "action": 'do_checkin',
                        "archive": "accesos_utils.py"
                    }
                },
                'answers': checkin
            })
        if check_in_manual:
            checkin.update({
                self.checkin_fields['checkin_image']: check_in_manual.get('image', []),
                self.checkin_fields['commentario_checkin_caseta']: check_in_manual.get('comment', '')
            })
        if fotografia:
            checkin.update({
                self.checkin_fields['fotografia_inicio_turno']: fotografia
            })
        grupo_roles_payload = [
            {
                self.ROL_CATALOG_OBJ_ID: {
                    self.f['rol']: rol
                }
            }
            for rol in roles
        ]
        asistencia_answers = {
            self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                self.Location.f['location']: location,
                self.Location.f['area']: area
            },
            self.f['tipo_guardia']: 'guardia_regular',
            self.checkin_fields['checkin_type']: 'iniciar_turno',
            self.f['image_checkin']: fotografia,
            self.f['grupo_roles']: grupo_roles_payload
        }

        if nombre_suplente:
            asistencia_answers.update({
                self.f['tipo_guardia']: 'guardia_suplente',
                self.f['nombre_guardia_suplente']: nombre_suplente
            })

        registro_de_asistencia = self.do_attendance(asistencia_answers, geolocation=geolocation)

        resp_create = self.lkf_api.post_forms_answers(data)
        if resp_create.get('status_code') == 201:
            resp_create['json'].update({'boot_status':{'guard_on_duty':user_data['name']}})
            resp_create.update({'registro_de_asistencia': 'Correcto'})
            #! Rondines de su rol que quedaron sin guardia se asignan a quien acaba de entrar.
            self.assign_unassigned_rondines_on_checkin(location, roles, user_id, user_name, self.user.get('email', ''))
        return resp_create

    def do_checkout_aux_guard(self, user_id=None, checkin_id=None, location=None, area=None, guards=[], forzar=False, comments=False, fotografia=[]):
        """
        Realiza el checkout de los guardias auxiliares especificados en guards.
        """
        last_chekin = {}

        # Solo buscamos el último checkin de los guards especificados
        if not checkin_id and guards:
            last_chekin = self.get_guard_last_checkin(guards)
            checkin_id = last_chekin.get('_id')

        if not checkin_id:
            self.LKFException({
                "msg": "No encontramos un checking valido del cual podemos hacer checkout...",
                "title": "Una Disculpa!!!"
            })

        record = self.get_record_by_id(checkin_id)
        checkin_answers = record['answers']
        folio = record['folio']
        #! Se edita un registro existente: se respeta la zona horaria con la que se creo.
        timezone = record.get('timezone') or self.timezone or 'America/Monterrey'
        now_datetime = self.today_str(timezone, date_format='datetime')

        # Realiza el checkout solo de los guards especificados
        data = self.lkf_api.get_metadata(self.CHECKIN_CASETAS)
        checkin_answers = self.check_in_out_employees('out', now_datetime, checkin=checkin_answers, employee_list=guards)
        data['answers'] = checkin_answers
        response = self.lkf_api.patch_record(data=data, record_id=checkin_id)
        if response.get('status_code') in [200, 201, 202]:
            response.update({'registro_de_asistencia': self.close_guards_attendance([user_id], location, area, fotografia, user_id)})
        elif response.get('status_code') == 401:
            return self.LKFException({"title": "Advertencia", "msg":"El guardia NO tiene permisos sobre el formulario de cierre de casetas"})
        return response

    def guard_user_id(self, guard):
        """
        Id de usuario de un guardia del check-in de caseta. Los check-ins creados desde
        addons lo guardan en `id_usuario` y los de sanic en `user_id_jefes`; se acepta cualquiera.
        """
        ap = guard.get(self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID, {}) or {}
        return self.unlist(ap.get(self.mf['id_usuario']) or ap.get(self.f['user_id_jefes']))

    def same_user_id(self, user_id):
        """Normaliza un id de usuario a int para compararlo (puede llegar como str o en lista)."""
        user_id = self.unlist(user_id)
        try:
            return int(user_id)
        except (TypeError, ValueError):
            return None

    def kiosk_user_ids(self):
        """
        Usuarios kiosko de la cuenta: los que tienen la key de menu `kiosko_facial` en su
        ultimo registro de Configuracion de Menus. Solo sus registros pueden traer una marca
        de kiosko valida; cualquier cliente puede escribir `properties` al crear un registro.
        Cache de 60 s por cuenta.
        """
        now = time_module.time()
        hit = _KIOSK_USERS_CACHE.get(self.account_id)
        if hit and hit[1] > now:
            return hit[0]
        mf = self.menu_form_fields
        rows = self.cr.aggregate([
            {"$match": {"form_id": self.MENUS_FORM, "deleted_at": {"$exists": False}}},
            {"$sort": {"_id": -1}},
            {"$group": {
                "_id": f"$answers.{self.USUARIOS_OBJ_ID}.{mf['usuario_id']}",
                "keys": {"$first": f"$answers.{mf['elementos']}.{self.MENUS_CATALOG_OBJ_ID}.{mf['key']}"},
            }},
        ])
        ids = []
        for row in rows:
            keys = [self.unlist(k) for k in (row.get('keys') or [])]
            uid = self.same_user_id(row.get('_id'))
            if uid and KIOSKO_PROP in keys:
                ids.append(uid)
        _KIOSK_USERS_CACHE[self.account_id] = (ids, now + 60)
        return ids

    def owner_match(self, user_id):
        """
        Filtro de Mongo para "registro de este usuario": lo creo el, o lo creo un usuario
        kiosko a su nombre (properties.kiosko_facial.user_id). Acepta un id o una lista.
        La marca solo cuenta si quien creo el registro es usuario kiosko; los registros que
        un kiosko hizo a nombre de otro ya no cuentan como del kiosko.
        """
        value = {'$in': list(user_id)} if isinstance(user_id, (list, tuple, set)) else user_id
        kiosks = self.kiosk_user_ids()
        return {'$or': [
            {'created_by_id': value, '$or': [
                {f'properties.{KIOSKO_PROP}.user_id': {'$exists': False}},
                {'created_by_id': {'$nin': kiosks}},
            ]},
            {f'properties.{KIOSKO_PROP}.user_id': value, 'created_by_id': {'$in': kiosks}},
        ]}

    def owner_fields(self):
        """Proyeccion del dueno real: el empleado de la marca si la puso un usuario kiosko; si no, quien lo creo."""
        marca = f'$properties.{KIOSKO_PROP}'
        valida = {'$and': [
            {'$ne': [{'$ifNull': [f'{marca}.user_id', None]}, None]},
            {'$in': ['$created_by_id', self.kiosk_user_ids()]},
        ]}
        return {
            'created_by_id': {'$cond': [valida, f'{marca}.user_id', '$created_by_id']},
            'created_by_name': {'$cond': [valida, f'{marca}.name', '$created_by_name']},
            'created_by_email': {'$cond': [valida, f'{marca}.email', '$created_by_email']},
        }

    def do_checkout(self, checkin_id=None, location=None, area=None, guards=[], forzar=False, comments=False, fotografia=[], guard_id=None):
        """
        Se encarga de hacer el check out de un empleado.

        Args:
            checkin_id (str): Id del check in.
            location (str): Ubicacion.
            area (str): Area.
            guards (list): Lista de guardias.
            forzar (bool): Forzar el check out.
            comments (bool): Comentarios.
            fotografia (list): Fotografia.

        Returns:
            dict: Response.
        """

        if guard_id:
            user_id = guard_id
        elif guards:
            user_id = guards[0]
        else:
            user_id = self.user.get('user_id')

        user_data = self.lkf_api.get_user_by_id(user_id)
        last_chekin = {}

        if not checkin_id:
            return self.LKFException({"msg":"No encontramos un checking valido del cual podemos hacer checkout...", "title": "Advertencia"})

        is_caseta_open = self.is_boot_available(location, area)
        if not is_caseta_open:
            msg = f"No se puede hacer check-out sin antes haber hecho check-in. Caseta: {location} - {area}."
            return self.LKFException({"msg":msg, "title": "Advertencia"})

        record = self.get_record_by_id(checkin_id)
        checkin_answers = record['answers']
        folio = record['folio']
        #! Se edita un registro existente: se respeta la zona horaria con la que se creo.
        timezone = record.get('timezone') or self.timezone or 'America/Monterrey'
        now_datetime = self.today_str(timezone, date_format='datetime')
        area = checkin_answers.get(self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID,{}).get(self.f['area'])
        location = checkin_answers.get(self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID,{}).get(self.f['location'])
        rec_guards = checkin_answers.get(self.checkin_fields['guard_group'])
        guards_in = sum(
            1
            for guard in rec_guards
            if not guard.get(self.checkin_fields['checkout_date'])
        )
        actual_guard_id = self.same_user_id(user_id)
        for guard in rec_guards:
            fecha_cierre_turno = guard.get(self.checkin_fields['checkout_date'])
            guard_id = self.guard_user_id(guard)
            if not fecha_cierre_turno and guards_in > 1 and self.same_user_id(guard_id) == actual_guard_id:
                resp = self.do_checkout_aux_guard(user_id=guard_id, checkin_id=checkin_id, guards=[self.same_user_id(guard_id)], location=location, area=area, fotografia=fotografia)
                return resp

        #! Quien cierra ya no esta dentro (p. ej. le dio dos veces a "Cerrar turno") y siguen
        #! guardias en la caseta: no se cierra la caseta completa salvo que sea un cierre forzado.
        caller_inside = any(
            not guard.get(self.checkin_fields['checkout_date'])
            and self.same_user_id(self.guard_user_id(guard)) == actual_guard_id
            for guard in rec_guards
        )
        if not guards and not forzar and guards_in > 0 and not caller_inside:
            msg = "Tu turno ya está cerrado. La caseta no se cerró porque todavía hay guardias dentro."
            return self.LKFException({"msg": msg, "title": "Advertencia"})

        if not guards:
            checkin_answers[self.checkin_fields['commentario_checkin_caseta']] = \
                checkin_answers.get(self.checkin_fields['commentario_checkin_caseta'],'')
            checkin_answers[self.checkin_fields['checkin_type']] = 'cerrada'
            checkin_answers[self.checkin_fields['boot_checkout_date']] = now_datetime
            checkin_answers[self.checkin_fields['forzar_cierre']] = 'regular'

            if comments:
                checkin_answers[self.checkin_fields['commentario_checkin_caseta']] += comments + ' '
            if forzar:
                checkin_answers[self.checkin_fields['commentario_checkin_caseta']] += f"Cerrado por: {user_data.get('name', '')}"
                checkin_answers[self.checkin_fields['forzar_cierre']] = 'forzar'

        #! Guardias que siguen dentro: son a los que este checkout les cierra el turno.
        open_guard_ids = [
            self.guard_user_id(guard)
            for guard in rec_guards
            if not guard.get(self.checkin_fields['checkout_date'])
        ]
        closed_user_ids = [uid for uid in open_guard_ids if not guards or uid in guards]

        data = self.lkf_api.get_metadata(self.CHECKIN_CASETAS)
        checkin_answers = self.check_in_out_employees('out', now_datetime, checkin=checkin_answers, employee_list=guards)
        data['answers'] = checkin_answers

        if fotografia:
            checkin_answers.update({
                self.checkin_fields['fotografia_cierre_turno']: fotografia
            })

        response = self.lkf_api.patch_record( data=data, record_id=checkin_id)
        if response.get('status_code') in [200, 201, 202]:
            response.update({'registro_de_asistencia': self.close_guards_attendance(closed_user_ids, location, area, fotografia, user_id)})
        elif response.get('status_code') == 401:
            return self.LKFException({"title": "Advertencia", "msg":"El guardia NO tiene permisos sobre el formulario de cierre de casetas"})
        return response

    def search_guard_asistance(self, location, area, guard):
        query = [
            {"$match": {
                "deleted_at":{"$exists":False},
                "form_id": self.REGISTRO_ASISTENCIA,
                f"answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.f['location']}": location,
                f"answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.f['area']}": area,
                f"answers.{self.f['fecha_cierre_turno']}": {"$exists": False},
                **self.owner_match(guard),
            }},
            {"$sort": {"created_at": -1}},
            {"$project": {
                "_id": 1,
            }}
        ]
        resp = self.format_cr(self.cr.aggregate(query))
        format_resp = []
        if resp:
            format_resp = [r.get('_id', r.get('id', '')) for r in resp]
        return format_resp

    def _zona_empleado(self):
        '''
        Zona horaria con la que se guardan entrada y salida de la bitacora.
        [1477] Es la misma que usa _do_access para la fecha_entrada, asi entrada
        y salida quedan en la misma zona y la duracion sale bien aunque la
        cuenta tenga usuarios en otras zonas.
        '''
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True) or {}
        return employee.get('timezone') or self.user.get('timezone') or 'America/Monterrey'

    def formato_duracion(self, segundos):
        '''
        [1477] Duracion legible de una visita: sin segundos y solo las partes
        que no son cero. Reemplaza al HH:MM:SS, que pasando las 24 h volvia a
        empezar desde cero (25 h 5 min quedaba como 01:05:30).

            40 s            -> 'Menos de 1 min'
            25 min          -> '25 min'
            3 h 25 min      -> '3 h 25 min'
            25 h 5 min      -> '1 día 1 h 5 min'
            50 h            -> '2 días 2 h'

        Una duracion negativa (entrada vieja guardada en otra zona) se toma
        como 0 para no guardar basura: queda 'Menos de 1 min'.
        '''
        minutos = int(max(segundos or 0, 0) // 60)
        if minutos < 1:
            return 'Menos de 1 min'
        dias, resto = divmod(minutos, 24 * 60)
        horas, mins = divmod(resto, 60)
        partes = []
        if dias:
            partes.append(f"{dias} día{'s' if dias != 1 else ''}")
        if horas:
            partes.append(f"{horas} h")
        if mins:
            partes.append(f"{mins} min")
        return ' '.join(partes)

    def _comentarios_salida(self, comentarios):
        '''
            Filas del grupo de comentarios de la bitacora para los comentarios
            capturados en la salida (tipo 'salida').
        '''
        return [
            {
                self.bitacora_fields['comentario']: c.get('comentario_pase'),
                self.bitacora_fields['tipo_comentario']: 'salida',
            }
            for c in comentarios or [] if c.get('comentario_pase')
        ]

    def _patch_bitacora_salida(self, answers, folio):
        res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_ACCESOS, folios=[folio])
        if isinstance(res, dict) and res.get('status_code', 200) >= 400:
            msg = (res.get('json') or {}).get('error') or 'No se pudo registrar la salida.'
            self.LKFException({"status_code": 400, "msg": msg})
        return res

    def do_out(self, qr, location, area, gafete_id=None, record_id=None, comentarios=None):
        '''
            Realiza el cambio de estatus de la forma de bitacora, relacionada a la salida, como parametro
            es necesesario enviar el nombre del visitante que es el unico dato qu se encuentra en la forma
            comentarios: [{'comentario_pase': str}] capturados en la salida; se guardan en la
            bitacora con tipo 'salida'.
        '''
        response = False
        last_check_out = self.get_last_user_move(qr, location, record_id)
        print("last", last_check_out)
        if last_check_out.get('status_gafete') and last_check_out.get('status_gafete')!= "entregado":
            self.LKFException({"status_code":400, "msg":f"Se necesita liberar el gafete antes de regitrar la salida"})
        if not location:
            self.LKFException({"status_code":400, "msg":f"Se requiere especificar una ubicacion de donde se realizara la salida."})
        if not area:
            self.LKFException({"status_code":400, "msg":f"Se requiere especificar el area de donde se realizara la salida."})
        if not last_check_out.get('folio'):
            self.LKFException({"status_code":400, "msg":f"Este pase no tiene una entrada registrada en {location}."})
        if last_check_out.get('ubicacion_entrada') not in self.get_booth_locations(area, location):
            self.LKFException({"status_code":400, "msg":f"Este usuario ingreso en {last_check_out.get('ubicacion_entrada')} y no puede salir en {location}."})
        if last_check_out.get('folio'):
            folio = last_check_out.get('folio',0)
            checkin_date_str = last_check_out.get('checkin_date')
            # [1477] La salida usa la zona del empleado, igual que la entrada
            #   (_do_access). Antes era America/Mexico_City fija: con un empleado
            #   en Cancun la salida quedaba 1 h atras.
            fecha_hora_str = self.today_str(self._zona_empleado(), date_format='datetime')
            # [1477] Las dos fechas estan en la misma zona y sin tz: se restan
            #   directo. La duracion va en formato legible (formato_duracion).
            segundos = (
                datetime.strptime(fecha_hora_str, '%Y-%m-%d %H:%M:%S')
                - datetime.strptime(checkin_date_str, '%Y-%m-%d %H:%M:%S')
            ).total_seconds()
            duration = self.formato_duracion(segundos)
            if self.user_in_facility(status_visita=last_check_out.get('status_visita')):
                answers = {
                    f"{self.mf['tipo_registro']}":'salida',
                    f"{self.mf['fecha_salida']}":fecha_hora_str,
                    f"{self.mf['duracion']}":duration,
                    f"{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}": {
                        f"{self.mf['nombre_area_salida']}": area,
                    },

                }
                # patch_multi_record no acepta el grupo como lista: {-1: fila}
                #   agrega una fila al final sin tocar las de la entrada. Va una
                #   fila por patch; la primera viaja con la salida.
                grupo = self.bitacora_fields['grupo_comentario']
                filas = self._comentarios_salida(comentarios)
                if filas:
                    answers[grupo] = {-1: filas[0]}
                response = self._patch_bitacora_salida(answers, folio)
                # La salida ya quedo registrada: si falla un comentario extra no
                #   se regresa error (el guardia reintentaria una salida hecha).
                for fila in filas[1:]:
                    try:
                        self._patch_bitacora_salida({grupo: {-1: fila}}, folio)
                    except Exception as e:
                        print(f"do_out: no se guardo comentario de salida en {folio}: {e}")
        if not response:
            self.LKFException({"status_code":400, "msg":f"El usuario no se encuentra dentro de la Ubicacion: {location}."})
        return response

    def do_validacion_certificado(self, cert, detail=False):
        res = {}
        nombre = cert['nombre_permiso']
        status_doc = cert.get('status_doc_cetrificado', 'vencido')
        status = cert.get('status_cetrificado', 'pendiente')
        if detail:
            data = {}
            data['documento'] = status_doc
            data['autorizacion'] = status
        if status_doc.lower() == 'activo' and status.lower() == 'autorizado':
            if detail:
                data['status'] = 'Autorizado'
            else:
                res = "Autorizado"
        else:
            if detail:
                data['status'] = 'NO Autorizado'
            else:
                res = "NO Autroizado"
        if detail:
            res[nombre] = data
        return res

    def extends_date_of_pass(self, qr_code, update_obj):
        if not qr_code:
            return self.LKFException({'title': 'Error', 'msg': 'No se proporciono el QR code'})
        if not update_obj.get('fecha_desde'):
            return self.LKFException({'title': 'Error', 'msg': 'No se proporciono una fecha valida'})

        answers = {}
        answers[self.mf['fecha_desde_visita']] = update_obj.get('fecha_desde')
        answers[self.mf['fecha_desde_hasta']] = update_obj.get('fecha_hasta', None)

        if answers:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.PASE_ENTRADA, record_id=[qr_code,])
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                return res
            else:
                return res
        return False

    def close_orphaned_checkin(self, orphaned_record, closed_record):
        """Cierra un registro de checkin huérfano usando la hora de cierre
        del registro más reciente ya cerrado. Actualiza tanto el estatus
        general de la caseta como el checkin_status individual de cada guardia."""
        record_id = orphaned_record.get('_id', orphaned_record.get('id'))
        checkout_time = closed_record.get('boot_checkout_date', self.today_str(date_format='datetime'))
        data = self.lkf_api.get_metadata(self.CHECKIN_CASETAS)
        record = self.get_record_by_id(record_id)
        answers = record['answers']
        answers[self.checkin_fields['checkin_type']] = 'cerrada'
        answers[self.checkin_fields['boot_checkout_date']] = checkout_time
        answers[self.checkin_fields['forzar_cierre']] = 'forzar'
        for guard in answers.get(self.f['guard_group'], []):
            if guard.get(self.checkin_fields['checkin_status']) != 'salida':
                guard[self.checkin_fields['checkin_status']] = 'salida'
                guard[self.checkin_fields['checkout_date']] = checkout_time
        data['answers'] = answers
        return self.lkf_api.patch_record(data=data, record_id=record_id)

    def close_rondines(self, list_of_rondines, timezone='America/Mexico_City'):
        #- Expirados son lo que esta en status programados y que tienen mas de 24 de programdos
        # - en progreso son lo que estan con status progreso y tienen mas de 1 hr de su ultimo check.
        answers = {}
        tiz = pytz.timezone(timezone)
        ahora_cierre = datetime.now(tiz)

        rondines_expirados = []
        rondines_en_proceso_vencidos = []

        for rondin in list_of_rondines:
            estatus = rondin.get('estatus_del_recorrido')
            fecha_programacion_str = rondin.get('fecha_programacion')
            user_id = self.unlist(rondin.get('rondinero_id', 0))
            user_data = self.lkf_api.get_user_by_id(user_id)
            user_timezone = user_data.get('timezone', 'America/Mexico_City')
            tz = pytz.timezone(user_timezone)
            ahora = datetime.now(tz)

            if estatus == 'programado' and fecha_programacion_str:
                fecha_programacion = tz.localize(datetime.strptime(fecha_programacion_str, '%Y-%m-%d %H:%M:%S'))
                if ahora > fecha_programacion + timedelta(hours=24):
                    rondines_expirados.append(rondin)
            elif estatus == 'en_proceso':
                areas = rondin.get('areas_del_rondin', [])
                ultima_fecha = None
                for area in areas:
                    fecha_str = area.get('fecha_hora_inspeccion_area', '')
                    if fecha_str:
                        fecha = tz.localize(datetime.strptime(fecha_str, '%Y-%m-%d %H:%M:%S'))
                        if not ultima_fecha or fecha > ultima_fecha:
                            ultima_fecha = fecha
                if ultima_fecha and ahora > ultima_fecha + timedelta(minutes=15):
                    rondines_en_proceso_vencidos.append(rondin)

        rondines_ids = []
        rondines_expirados = rondines_expirados + rondines_en_proceso_vencidos
        for rondin in rondines_expirados:
            rondines_ids.append(rondin.get('_id'))

        answers[self.f['estatus_del_recorrido']] = 'cerrado'
        answers[self.f['fecha_fin_rondin']] = ahora_cierre.strftime('%Y-%m-%d %H:%M:%S')

        # print(stop)
        if answers:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=rondines_ids)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                return res
            else:
                return res

    def calcula_total_depositos(self):
        depositos = self.answers.get(self.incidence_fields['datos_deposito_incidencia'],[])
        return sum([x[self.incidence_fields['cantidad']] for x in depositos])

    def catalogos_pase_area(self, location_name, uso=None):
        # sin `uso` no aplica marca ni permisos: mismo comportamiento de siempre.
        # se conserva la llave de respuesta por compatibilidad con clave10 y soter
        if uso == 'pases':
            res = self.get_areas_pase(location_name)
        else:
            res = self.get_areas_modulo(location_name, uso=uso)
        return {"areas_by_location": res.get('areas_by_location', [])}

    def catalogo_tipo_concesion(self, tipo=""):
        catalog_id = self.ACTIVOS_FIJOS_CAT_ID
        form_id= self.CONCESSIONED_ARTICULOS
        response=[]
        if tipo:
            options = {
                "group_level": 2,
                "startkey": [tipo],
                "endkey": [f"{tipo}\n"]
            }
            res= self.catalogo_view(catalog_id, form_id, options)
            if res:
                # Se obtienen datos extras de los articulos
                # Nombre, imagen y costo.
                response = self.get_more_info_conscessioned_articles(res)
        else:
            response= self.catalogo_view(catalog_id, form_id)
        print(response)
        return response

    def get_roles_usuario(self, user_id):
        """
        Roles configurados para user_id en el grupo repetitivo "Roles" de
        configuracion_areas_y_empleados (fuente de verdad para validar roles
        de turno; no confundir con self.f['grupo_roles'], que es el grupo de
        roles de registro_de_asistencia/configuracion_de_recorridos).

        No se referencia el obj_id del catalogo embebido dentro de
        roles_grupo: ese obj_id cambia entre cuentas (cada cuenta puede
        tener embebido un catalogo distinto). Se proyecta el item completo
        del grupo y se deja que format_cr/_labels lo aplane, quedandose
        solo con el campo 'rol' (self.f['rol'], estable entre cuentas)
        sin importar que catalogo lo envuelva.
        """
        if not user_id:
            return []
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CONF_AREA_EMPLEADOS,
                **self._get_match_user_id(f"{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id),
            }},
            {'$unwind': f"$answers.{self.Employee.f['roles_grupo']}"},
            {'$project': {
                '_id': 0,
                'roles': f"$answers.{self.Employee.f['roles_grupo']}",
            }},
        ]
        data = self.format_cr(self.cr.aggregate(query))
        return sorted([x['rol'] for x in data if x.get('rol')], key=self._orden_alfabetico)

    @staticmethod
    def _orden_alfabetico(valor):
        """Llave para ordenar textos A-Z sin importar mayusculas ni acentos."""
        texto = valor if isinstance(valor, str) else str(valor)
        return unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode().lower()

    def catalogos_pase_location(self):
        """
        Ubicaciones, areas y roles del usuario para el pase de entrada.
        Las areas ya vienen filtradas por permisos y por la marca de uso "pases".
        """
        res = self.get_areas_pase()
        res.pop('areas_by_location', None)
        res['roles_usuario'] = self.get_roles_usuario(self.user.get("user_id"))
        return res

    def catalagos_pase_no_jwt(self, qr_code, account_id=''):
        # se quito porque ya no se edita el pase
        # cat_vehiculos= self.catalogo_vehiculos({})
        # cat_estados= self.catalogo_estados({})
        pass_selected = self.get_pass_custom(qr_code)

        ubicaciones = pass_selected.get('ubicacion', [])
        tipo_de_pase = pass_selected.get('tipo_de_pase', "")
        config_modulo_seguridad = self.get_config_modulo_seguridad(ubicaciones, tipo_de_pase, account_id=account_id)
        condiciones_servicio = config_modulo_seguridad.get('condiciones_servicio', {})
        permisos_certificaciones = config_modulo_seguridad.get('permisos_certificaciones',)

        res = {
            "pass_selected": pass_selected,
            "documento_de_condiciones_de_servicio": condiciones_servicio.get('doc_condiciones_servicio', ''),
            "url_de_condiciones_de_servicio": condiciones_servicio.get('url_condiciones_servicio', ''),
            "desc_condiciones_servicio": condiciones_servicio.get('desc_condiciones_servicio', ''),
            "permisos_certificaciones": permisos_certificaciones,
            "ubicaciones": config_modulo_seguridad.get('ubicaciones_info', []),
            "empresa": config_modulo_seguridad.get('empresa', {}),
            "logotipo_pase": config_modulo_seguridad.get('logotipo_pase', '')
        }
        return res

    def catalogo_categoria(self, options={}):
        catalog_id = self.ESTADO_ID
        form_id = self.PASE_ENTRADA
        group_level = options.get('group_level',1)
        return self.catalogo_view(catalog_id, form_id)

    def catalogo_estados(self):
        catalog_id = self.ESTADO_ID
        form_id = self.PASE_ENTRADA
        return self.catalogo_view(catalog_id, form_id)

    def catalogo_roles(self):
        options = {}
        catalog_id = self.ROL_CATALOG_ID
        form_id = self.BITACORA_RONDINES
        roles = self.catalogo_view(catalog_id, form_id, options)
        return sorted(roles, key=self._orden_alfabetico) if isinstance(roles, list) else roles

    def catalogo_incidencias(self, cat="", sub_cat=""):
        # selector = {} #Aqui filtras igual que con mongo de que answers.tal.tal: name_hotel
        # fields = ["_id"] #Aqui que te retorne los campos que quieras

        # mango_query = {
        #     "selector": selector,
        #     "fields": fields,
        #     "limit": 1000
        # }

        # row_catalog = self.lkf_api.search_catalog(self.LISTA_INCIDENCIAS_CAT_ID, mango_query)
        # print(f"Consulta de catálogo: {row_catalog}")



        catalog_id = self.LISTA_INCIDENCIAS_CAT_ID
        form_id = self.BITACORA_INCIDENCIAS
        options={}
        search=""
        # cat= ""
        # sub_cat= ""

        if cat and sub_cat:
            options = {
                "group_level": 3,
                "startkey": [cat,sub_cat],
                "endkey": [cat, f"{sub_cat}\n"]
            }
            search="incidence"
        else:
            if cat and not sub_cat:
                options = {
                    "group_level": 2,
                    "startkey": [cat],
                    "endkey": [f"{cat}\n"]
                }
                search="sub_catalog"
            if sub_cat and not cat:
                options = {
                    "group_level": 3,
                    "startkey": [sub_cat],
                    "endkey": [f"{sub_cat}\n"]
                }
                search="incidence"

        res = self.lkf_api.catalog_view(catalog_id, form_id, options)
        formatted= {
            "selected":cat,
            "data":res,
            "type": search
        }
        if res == [None] and cat and not sub_cat:
            res_obj = self.catalogo_incidencias(cat="", sub_cat= cat)
            formatted["selected"] = cat
            formatted["data"] = res_obj["data"]
            formatted["type"] = "incidence"
        return formatted

    def catalogo_vehiculos(self):
        catalog_id = self.TIPO_VEHICULOS_CAT_ID
        form_id = self.PASE_ENTRADA
        return self.catalogo_view(catalog_id, form_id)

    def catalogo_tipo_equipo(self):
        catalog_id = self.TIPO_EQUIPOS_CAT_ID
        form_id = self.PASE_ENTRADA
        return self.catalogo_view(catalog_id, form_id)

    def catalogo_view(self, catalog_id, form_id, options={}, detail=False):
        catalog_id = catalog_id
        form_id = form_id
        res = self.lkf_api.catalog_view(catalog_id, form_id, options)
        if detail:
            if res and len(res) > 0:
                res = self._labels(res[0])
                res = {k:v[0] for k,v in res.items() if len(v)>0}
        return res

    def catalog_visita_a_pases(self, visita_a):
        if visita_a == 'Usuario Actual':
            employee = self.Employee.get_employee_data(user_id=self.user.get('user_id'), get_one=True)
            if not employee and self.user.get('email'):
                employee = self.Employee.get_employee_data(email=self.user.get('email'), get_one=True)
            if not employee and self.user.get('username'):
                employee = self.Employee.get_employee_data(username=self.user.get('username'), get_one=True)
            self.employee = employee
            return {
                self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                    self.mf['nombre_empleado']: employee.get('worker_name'),
                    self.mf['telefono_visita_a']: [self.unlist(employee.get('new_user_phone', employee.get('telefono2', employee.get('telefono1', ''))))],
                    self.mf['email_visita_a']: [self.unlist(employee.get('new_user_email', employee.get('usuario_email', '')))],
                    self.mf['user_id_empleado']: [self.unlist(employee.get('user_id_id', employee.get('usuario_id', '')))],
                    self.mf['departamento_empleado']: [self.unlist(employee.get('worker_department', ''))],
                    self.mf['puesto_empleado']: [self.unlist(employee.get('worker_position', ''))],
                }
            }
        visita_set = {
            self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID:{
                self.mf['nombre_empleado'] : visita_a,
                }
            }
        options_vistia = {
              "group_level": 2,
              "startkey": [visita_a],
              "endkey": [f"{visita_a}\n",{}],
            }
        cat_visita = self.catalogo_view(self.CONF_AREA_EMPLEADOS_CAT_ID, self.PASE_ENTRADA, options_vistia)
        if len(cat_visita) > 0:
            cat_visita =  {key: [value,] for key, value in cat_visita[0].items() if value}
        visita_set[self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID].update(cat_visita)
        return visita_set

    def catalogo_config_area_empleado(self, bitacora, location=''):
        #TODO Verificar si objetos perdidos tambien necesita solo los empleados de una location
        #TODO Mejorar funcion, de momento funcional
        catalog_id = self.CONF_AREA_EMPLEADOS_CAT_ID
        if bitacora == 'Objetos Perdidos':
            form_id= self.BITACORA_OBJETOS_PERDIDOS
            response = self.lkf_api.catalog_view(catalog_id, form_id)
        elif bitacora == 'Incidencias':
            form_id= self.BITACORA_INCIDENCIAS
            if location:
                options = {
                    "group_level": 2,
                    "startkey": [
                        location
                    ],
                    "endkey": [
                        f"{location}\n",
                    ]
                }
            else:
                form_id= self.BITACORA_OBJETOS_PERDIDOS
                options = {}
            response = self.lkf_api.catalog_view(catalog_id, form_id, options)
        return response

    def catalogo_config_area_empleado_apoyo(self):
        catalog_id = self.CONF_AREA_EMPLEADOS_AP_CAT_ID
        form_id= self.BITACORA_FALLAS
        return self.lkf_api.catalog_view(catalog_id, form_id)

    def catalogo_falla(self, tipo=""):
        options={}
        if tipo:
            options = {
                'startkey': [tipo],
                'endkey': [f"{tipo}\n",{}],
                'group_level':2
            }
        catalog_id = self.LISTA_FALLAS_CAT_ID
        form_id = self.BITACORA_FALLAS
        return self.catalogo_view(catalog_id, form_id, options)

    def catalogo_tipo_articulo(self, tipo=""):
        options={}
        if tipo:
            options = {
                'startkey': [tipo],
                'endkey': [f"{tipo}\n",{}],
                'group_level':2
            }
        catalog_id = self.TIPO_ARTICULOS_PERDIDOS_CAT_ID
        form_id = self.BITACORA_OBJETOS_PERDIDOS
        return self.catalogo_view(catalog_id, form_id, options)

    def check_status_code(self, data_response):
        for item in data_response:
            if 'status_code' in item[1]:
                return {'status_code':item[1]['status_code']}
            else:
                return {'status_code':'400'}

    def check_in_out_employees(self,  checkin_type, check_datetime, checkin={}, employee_list=[], **kwargs):
        checkin_status = 'entrada' if checkin_type == 'in' else 'salida'
        date_id = 'checkin_date' if checkin_type == 'in' else 'checkout_date'
        checkin[self.f['guard_group']] = checkin.get(self.f['guard_group'],[])
        if checkin_type == 'out':
            for guard in checkin[self.f['guard_group']]:
                user_id = int(self.guard_user_id(guard) or 0)
                if guard[self.checkin_fields['checkin_status']] != checkin_status:
                    if not employee_list:
                        guard[self.checkin_fields['checkin_status']] = checkin_status
                        guard[self.checkin_fields[date_id]] = check_datetime
                    elif user_id in employee_list:
                        guard[self.checkin_fields['checkin_status']] = checkin_status
                        guard[self.checkin_fields[date_id]] = check_datetime
        elif employee_list:
            for idx, guard in enumerate(employee_list):
                empl_cat = {}
                empl_cat[self.f['worker_name_b']] = guard.get('name')
                if isinstance(guard.get('usuario_id'), list):
                    empl_cat[self.mf['id_usuario']] = [(guard.get('usuario_id', [])[0]),]
                else:
                    empl_cat[self.mf['id_usuario']] = [guard.get('user_id'),]
                guard_data = {
                        self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID : empl_cat,
                        self.checkin_fields['checkin_position']:'guardia_de_apoyo',
                        self.checkin_fields['checkin_status']:checkin_status,
                        self.checkin_fields[date_id]:check_datetime,
                        self.checkin_fields['nombre_suplente']:guard.get("nombre_suplente",''),
                       }
                if kwargs.get('employee_type'):
                    guard_data.update({self.checkin_fields['checkin_position']: kwargs['employee_type'] })
                elif idx == 0:
                    guard_data.update({self.checkin_fields['checkin_position']: self.chife_guard})
                else:
                    guard_data.update({self.checkin_fields['checkin_position']: self.support_guard})
                checkin[self.f['guard_group']] += [guard_data,]
        return checkin

    def checkin_data(self, employee, location, area, checkin_type, now_datetime):
        set_type = self.set_boot_status(checkin_type)
        checkin = {
            self.f['checkin_type']: set_type,
            self.f['boot_checkin_date'] : now_datetime,
            self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID : {
                self.f['location']: location,
                self.f['area']: area,
                self.f['worker_name']: employee.get('worker_name'),
            },

        }
        return checkin

    def config_get_guards_positions(self):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PUESTOS_GUARDIAS,
            }
        unwind = {'$unwind': f"$answers.{self.f['guard_group']}"}
        query = [
            {'$match': match_query },
            {'$unwind': f"$answers.{self.f['guard_group']}"},
            {'$project':{
                "_id":0,
                'tipo_de_guardia': f"$answers.{self.f['guard_group']}.{self.mf['tipo_de_guardia']}",
                'puesto': f"$answers.{self.f['guard_group']}.{self.PUESTOS_OBJ_ID}.{self.f['worker_position']}"
                }
            },
            {'$unwind': f"$tipo_de_guardia"},
            {'$group':{
                '_id':{
                    'tipo_de_guardia':'$tipo_de_guardia'
                    },
                'puestos': {'$addToSet':'$puesto'}
                }
            },
            {'$project':{
                "_id":0,
                'tipo_de_guardia': '$_id.tipo_de_guardia',
                'puestos': '$puestos',
                }
            },
            {'$sort': {'tipo_de_guardia':1}}
            ]
        return self.format_cr_result(self.cr.aggregate(query))

    def create_article_concessioned(self, data_articles):
        """
        Servicio para crear articulos concesionados

        """
        #---Define Metadata
        answers = {
            self.cons_f['status_concesion']:"abierto"
        }
        # Mapeo de campos (JSON -> ID mapping key)

        if data_articles.get('equipos'):
            equipos = data_articles.pop('equipos')
        else:
            self.LKFException("Se requiere enviar lista de equipos concesionados")

        # Procesar campos principales
        for key, value in data_articles.items():
            if '.' in self.cons_f[key]:
                catalog_id, field_id = self.cons_f[key].split('.')
                answers[catalog_id] = answers.get(catalog_id,{})
                if key in ['persona_email_concesion', 'persona_id_concesion'] and type(value) in (str, int, float ) :
                    answers[catalog_id][field_id] = [value,]
                else:
                    answers[catalog_id][field_id] = value
            else:
                answers[self.cons_f[key]] = value

        # persona_nombre_concesion es una ruta de catalogo ("catalogo.campo") y en answers
        # queda anidada, asi que se revisa el dato recibido y no la llave de answers.
        if data_articles.get('persona_nombre_concesion'):
            answers[self.cons_f['tipo_persona_solicita']] = 'empleado'
        else:
            answers[self.cons_f['tipo_persona_solicita']] = 'otro'

        # Guardia que entrega: el usuario logueado. Empresa: la que capture el guardia
        # (visitantes); para empleados, la empresa de la cuenta.
        answers[self.cons_f['guardia_entrega_concesion']] = self._nombre_usuario_logueado()
        if not answers.get(self.cons_f['empresa_concesion']) and data_articles.get('persona_nombre_concesion'):
            answers[self.cons_f['empresa_concesion']] = self._empresa_cuenta()

        # Plazo de devolución de cada equipo, de la forma Activos Fijos, y fecha desde la
        # que cuenta (la de la concesión; si no viene, ahora).
        nombres = [e.get('nombre_equipo') for e in equipos if e.get('nombre_equipo')]
        plazos = {}
        for a in (self.get_more_info_conscessioned_articles(nombres) if nombres else []):
            nombre, horas = self.unlist(a.get('article_name')), self._horas_plazo(a.get('article_plazo'))
            if nombre and horas and nombre not in plazos:
                plazos[nombre] = horas
        inicio = self._fecha_concesion_dt(data_articles.get('fecha_concesion'))

        answers[self.cons_f['grupo_equipos']] = []
        # Solo se guardan en el equipo los campos del grupo "equipos en prestamo";
        # cualquier otro id quedaria en Mongo pero LKF no lo mostraria.
        campos_grupo_equipos = (
            'nombre_equipo', 'categoria_equipo_concesion', 'costo_equipo_concesion',
            'imagen_equipo_concesion', 'cantidad_equipo_concesion', 'subotal_concesion_equipo',
            'id_movimiento', 'evidencia_prestamo', 'comentario_prestamo',
        )
        # Los fronts mandan la foto y el comentario del prestamo con los nombres
        # de los campos de Devoluciones; se traducen a los del prestamo.
        renombrar_prestamo = {
            'evidencia_entrega': 'evidencia_prestamo',
            'comentario_entrega': 'comentario_prestamo',
        }
        # Equipo
        for equipo in equipos:
            if equipo.get('id_movimiento') and ObjectId.is_valid(equipo['id_movimiento']):
                move_id = equipo['id_movimiento']
            else:
                move_id = str(ObjectId())
            eq = {
                self.cons_f['status_concesion_equipo']:"abierto",
                self.cons_f['id_movimiento'] : str(ObjectId())
            }
            for key, value in equipo.items():
                key = renombrar_prestamo.get(key, key)
                if key not in campos_grupo_equipos:
                    continue
                if '.' in self.cons_f[key]:
                    catalog_id, field_id = self.cons_f[key].split('.')
                    eq[catalog_id] = eq.get(catalog_id,{})
                    if key in ['imagen_equipo_concesion','costo_equipo_concesion'] and type(value) in (str, int, float ):
                        eq[catalog_id][field_id] = [value,]
                    else:
                        eq[catalog_id][field_id] = value
                else:
                    eq[self.cons_f[key]] = value

            # Plazo (detalle del catálogo, junto al costo) y fecha límite de devolución.
            # La fecha límite la puede mandar el front (el guardia la cambió); si no, se calcula.
            plazo = plazos.get(equipo.get('nombre_equipo')) or self.PLAZO_DEVOLUCION_DEFAULT
            catalog_id, field_id = self.cons_f['plazo_devolucion'].split('.')
            eq[catalog_id] = eq.get(catalog_id, {})
            eq[catalog_id][field_id] = [plazo,]
            limite = self._fecha_concesion_dt(equipo.get('fecha_limite_devolucion')) if equipo.get('fecha_limite_devolucion') else None
            if limite and limite <= inicio:
                self.LKFException(f"La fecha límite de devolución de {equipo.get('nombre_equipo', 'un equipo')} debe ser posterior a la fecha de la concesión.")
            limite = limite or inicio + timedelta(hours=plazo)
            eq[self.cons_f['fecha_limite_devolucion']] = limite.strftime('%Y-%m-%d %H:%M:%S')
            answers[self.cons_f['grupo_equipos']].append(eq)
        metadata = self.lkf_api.get_metadata(form_id=self.CONCESSIONED_ARTICULOS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de Concesion Unica",
                    "Action": "create_article_concessioned",
                    "File": "accesos/app.py"
                }
            },
        })
        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    # Horas para regresar un equipo que no tiene plazo en Activos Fijos
    PLAZO_DEVOLUCION_DEFAULT = 24

    def _nombre_usuario_logueado(self):
        """Nombre del usuario que hace la petición (guardia que entrega / recibe)."""
        user = self.lkf_api.get_user_by_id(self.user.get('user_id')) or {}
        return user.get('name') or self.user.get('username') or self.user.get('email')

    def _empresa_cuenta(self):
        """Nombre de la empresa de la cuenta: la del empleado dueño de la cuenta."""
        try:
            parent_id = self.user.get('parent_id') or self.account_id
            employee = self.Employee.get_employee_data(user_id=parent_id, get_one=True) or {}
            return self.unlist(employee.get('company', '')) or ''
        except Exception as e:
            print('No se pudo obtener la empresa de la cuenta', e)
            return ''

    def _horas_plazo(self, value):
        """Plazo en horas (> 0) o None."""
        try:
            horas = float(self.unlist(value))
        except (TypeError, ValueError):
            return None
        if horas <= 0:
            return None
        return int(horas) if horas.is_integer() else horas

    def _fecha_concesion_dt(self, value):
        """'YYYY-MM-DD HH:MM[:SS]' → datetime; si no viene o no se entiende, ahora en la zona del usuario."""
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                return datetime.strptime(str(value).strip(), fmt)
            except (TypeError, ValueError):
                continue
        ahora = self.today_str(tz_name=self.user.get('timezone') or 'America/Monterrey', date_format='datetime')
        return datetime.strptime(ahora, '%Y-%m-%d %H:%M:%S')

    def create_article_lost(self, data_articles):
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_OBJETOS_PERDIDOS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de Bitacora Articulo Perdido",
                    "Action": "create_article_lose",
                    "File": "accesos/app.py"
                }
            },
        })
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        #---Define Answers
        answers = {}
        for key, value in data_articles.items():
            if  key == 'tipo_articulo_perdido' or key == 'articulo_seleccion':
                if data_articles['tipo_articulo_perdido'] and not data_articles['articulo_seleccion']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                        self.perdidos_fields['tipo_articulo_perdido']: data_articles['tipo_articulo_perdido']
                        }
                elif data_articles['articulo_seleccion'] and not data_articles['tipo_articulo_perdido']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                        self.perdidos_fields['articulo_seleccion']: data_articles['articulo_seleccion']
                        }
                elif data_articles['articulo_seleccion'] and data_articles['tipo_articulo_perdido']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                    self.perdidos_fields['tipo_articulo_perdido']:data_articles['tipo_articulo_perdido'],
                    self.perdidos_fields['articulo_seleccion']:data_articles['articulo_seleccion']}

            elif  key == 'ubicacion_perdido' or key == 'area_perdido':
                if data_articles['ubicacion_perdido'] and not data_articles['area_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['ubicacion_perdido']:data_articles['ubicacion_perdido']}
                elif data_articles['area_perdido'] and not data_articles['ubicacion_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['area_perdido']:data_articles['area_perdido']}
                elif data_articles['area_perdido'] and data_articles['ubicacion_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['ubicacion_perdido']:data_articles['ubicacion_perdido'],
                    self.perdidos_fields['area_perdido']:data_articles['area_perdido']}
            elif key == 'quien_entrega_interno':
                answers[self.perdidos_fields['quien_entrega_catalog']] = {self.perdidos_fields['quien_entrega_interno']:value}
            elif key == 'locker_perdido':
                answers[self.perdidos_fields['locker_catalog']] = {self.perdidos_fields['locker_perdido']:value}
            else:
                answers.update({f"{self.perdidos_fields[key]}":value})
        metadata.update({'answers':answers})
        res=self.lkf_api.post_forms_answers(metadata)
        return res

    def create_badge(self, data_badge):
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_GAFETES_LOCKERS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de gafete",
                    "Action": "create_badge",
                    "File": "accesos/app.py"
                }
            },
        })
        #---Define Answers
        answers = {}
        for key, value in data_badge.items():
            if  key == 'ubicacion_gafete':
                answers[self.UBICACIONES_CAT_OBJ_ID] = {self.mf['ubicacion']:value}
            elif  key == 'caseta_gafete':
                answers[self.UBICACIONES_CAT_OBJ_ID] = {self.mf['nombre_area']:value}
            elif  key == 'visita_gafete':
                answers[self.mf['catalog_visita']] = {self.mf['nombre_visita']:value}
            elif  key == 'gafete_id':
                answers[self.GAFETES_CAT_OBJ_ID] = {self.gafetes_fields['gafete_id']:value}
            else:
                answers.update({f"{self.gafetes_fields[key]}":value})

        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    def create_paquete(self, data_paquete, notificacion=None):
        """
        Crea el registro de Paquetería y, si se guardó, avisa al destinatario por los
        canales de `notificacion` ({'canales': ['correo','sms'], 'email', 'telefono',
        'no_guia', ...}). Un envío fallido no revierte el paquete: se reporta en
        res['notificaciones'].
        """
        data_paquete = dict(data_paquete or {})
        # Versiones anteriores del front mandaban esta llave dentro del paquete; no es
        # un campo de la forma.
        notificacion_legacy = data_paquete.pop('notificacion_paqueteria', None)
        if not notificacion and notificacion_legacy:
            notificacion = {'canales': notificacion_legacy}
        metadata = self.lkf_api.get_metadata(form_id=self.PAQUETERIA)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de Paquetes",
                    "Action": "nuevo_paquete",
                    "File": "accesos/app.py"
                }
            },
        })
        answers = {}
        for key, value in data_paquete.items():
            if key == 'ubicacion_paqueteria':
                answers[self.UBICACIONES_CAT_OBJ_ID] = { self.mf['ubicacion']: value}
            elif  key == 'area_paqueteria':
                 answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID] = { self.mf['nombre_area']: value}
            elif  key == 'guardado_en_paqueteria':
                answers[self.LOCKERS_CAT_OBJ_ID] ={self.mf['locker_id']:value}
            elif key == 'proveedor':
                answers[self.PROVEEDORES_CAT_OBJ_ID] = {self.paquetes_fields['proveedor']:value}
            elif key == 'quien_recibe_paqueteria':
                answers[self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID] = {self.mf['nombre_empleado']:value}
            elif key == 'quien_recibe_otro':
                answers[self.paquetes_fields['quien_recibe_otro']] = value
            elif key in self.paquetes_fields:
                answers.update({f"{self.paquetes_fields[key]}":value})
        metadata.update({'answers':answers})
        res=self.lkf_api.post_forms_answers(metadata)
        if notificacion and res.get('status_code') in (200, 201):
            res['notificaciones'] = self._notificar_paquete_recibido(data_paquete, notificacion)
        return res

    def get_destinatarios_paqueteria(self):
        """
        Empleados para el destinatario de Paquetería con su contacto, para que el front
        llene solo el email y teléfono del aviso: [{'nombre', 'email', 'telefono'}].
        """
        def primero(emp, llaves):
            for llave in llaves:
                valor = emp.get(llave)
                if isinstance(valor, list):
                    valor = next((v for v in valor if v), None)
                if valor:
                    return str(valor).strip()
            return ''

        destinatarios = []
        for emp in self.Employee.get_employee_data() or []:
            nombre = emp.get('worker_name')
            if not nombre:
                continue
            destinatarios.append({
                'nombre': nombre,
                # Primero el usuario ligado (catálogo de Usuarios); si no trae, el de la
                # forma Empleados: Correo empresarial / Teléfono personal.
                'email': primero(emp, ('usuario_email', 'correo_empresarial')),
                'telefono': primero(emp, ('usuario_telefono', 'telefono1')),
            })
        return destinatarios

    def _notificar_paquete_recibido(self, paquete, notificacion):
        """Avisa al destinatario que llegó su paquete. Regresa {canal: {'ok', 'error'}}."""
        canales = notificacion.get('canales') or []
        nombre = (notificacion.get('destinatario') or paquete.get('quien_recibe_paqueteria')
                  or paquete.get('quien_recibe_otro') or '').strip()
        proveedor = paquete.get('proveedor') or 'paquetería'
        guia = notificacion.get('no_guia')
        lugar = ' – '.join(x for x in (paquete.get('ubicacion_paqueteria'), paquete.get('area_paqueteria')) if x)
        locker = paquete.get('guardado_en_paqueteria')
        resultado = {}

        if 'correo' in canales:
            email = (notificacion.get('email') or '').strip()
            mensaje = (
                f"Hola {nombre}, recibimos un paquete para ti de {proveedor}"
                + (f" (guía {guia})" if guia else '')
                + (f" en {lugar}" if lugar else '') + '.'
                + (f" Está guardado en {locker}." if locker else '')
                + " Puedes recogerlo en caseta."
            )
            if not email:
                resultado['correo'] = {'ok': False, 'error': 'Sin email del destinatario'}
            else:
                try:
                    r = self.send_email_notification({
                        'tipo': 'email', 'nombre': nombre, 'email_to': email,
                        'email_from': self.user.get('email', ''), 'mensaje': mensaje,
                    }, 'Paquete recibido', 'Paquetería')
                    ok = r.get('status_code') in (200, 201)
                    resultado['correo'] = {'ok': ok, 'error': None if ok else f"status {r.get('status_code')}"}
                except Exception as e:
                    resultado['correo'] = {'ok': False, 'error': str(e)[:200]}

        if 'sms' in canales:
            telefono = re.sub(r'\D', '', str(notificacion.get('telefono') or ''))
            texto = (
                f"Clave10: tienes un paquete de {proveedor}"
                + (f" en {lugar}" if lugar else '')
                + (f", guardado en {locker}" if locker else '')
                + ". Recógelo en caseta."
            )
            if len(telefono) < 10:
                resultado['sms'] = {'ok': False, 'error': 'Sin teléfono válido del destinatario'}
            else:
                r = self.send_sms_masiv(telefono, texto) or {}
                error = r.get('response') if r.get('statusCode') else None
                resultado['sms'] = {'ok': not error, 'error': str(error)[:200] if error else None}

        return resultado

    def upload_ics(self, id_forma_seleccionada, id_field, ics_content={}, meetings=[]):
        temp_dir = tempfile.gettempdir()  # Obtener el directorio temporal
        temp_file_path = os.path.join(temp_dir, "invite.ics")  # Crear la ruta para invite.ics

        #Creacion del invite.ics
        invite_content = self._get_ics_file(meetings=meetings)
        ics_data = invite_content.get(1)
        ics_content = ics_data.decode('utf-8')

        with open(temp_file_path, mode='w', encoding='utf-8') as temp_file:
            temp_file.write(ics_content)

        rb_file = open(temp_file_path, 'rb')  # Abrir el archivo para subirlo
        dir_file = {'File': rb_file}

        try:
            upload_data = {'form_id': id_forma_seleccionada, 'field_id': id_field}
            upload_url = self.lkf_api.post_upload_file(data=upload_data, up_file=dir_file)
            rb_file.close()
        except Exception as e:
            rb_file.close()
            os.remove(temp_file_path)
            print("Error al subir el archivo:", e)
            return {"error": "Fallo al subir el archivo"}

        try:
            file_url = upload_url['data']['file']
            update_file = {'file_name': "invite.ics", 'file_url': file_url}
        except KeyError:
            print('No se pudo obtener la URL del archivo')
            update_file = {"error": "Fallo al obtener la URL del archivo"}
        finally:
            os.remove(temp_file_path)  # Borrar el archivo temporal

        return update_file

    def create_enviar_msj(self, data_msj, data_cel_msj=None, folio=None):
        if not data_msj.get('enviado_desde'):
            data_msj['enviado_desde'] = 'Modulo de Accesos'
        return self.send_email_by_form(data_msj)

    def send_msj_pase(self, data_cel_msj=None, pre_sms=False, account=''):
        """
        Envía un mensaje de texto a un número de celular con información personalizada sobre un pase de invitación.

        Este método genera un mensaje en función de los datos proporcionados en `data_cel_msj`.
        Si `pre_sms` es `True`, indica que se enviara un mensaje pre-registro para completar el pase.
        En caso contrario, incluirá el mensaje de cuando se completa el pase.

        Args:
            data_cel_msj (dict): Un diccionario con los datos necesarios para personalizar el mensaje.
                Las claves esperadas son:
                    - 'nombre' (str): Nombre de la persona invitada.
                    - 'visita_a' (str): Nombre de la persona o entidad que invita.
                    - 'ubicacion' (str): Ubicación del evento o visita.
                    - 'link' (str): Enlace para completar el registro.
                    - 'fecha_desde' (str): Fecha de inicio de la invitación.
                    - 'fecha_hasta' (str): Fecha de finalización de la invitación.
                    - 'numero' (str): Número de teléfono al que se enviará el mensaje.
            pre_sms (bool): Si es `True`, se genera un mensaje con instrucciones de registro.
                            Si es `False`, se genera un mensaje de pase completado.

        Returns:
            dict: Un diccionario con el código de estado del envío. Por ejemplo:
                - {'status_code': 200} si el mensaje fue enviado exitosamente.
        """

        fecha_str_desde = data_cel_msj.get('fecha_desde', '')
        fecha_str_hasta = data_cel_msj.get('fecha_hasta', '')

        fecha_desde = datetime.strptime(fecha_str_desde, "%Y-%m-%d %H:%M:%S")
        if fecha_str_hasta:
            fecha_hasta = datetime.strptime(fecha_str_hasta, "%Y-%m-%d %H:%M:%S")

        mensaje=''
        if pre_sms:
            msg = f"Hola {data_cel_msj.get('nombre', '')}, {data_cel_msj.get('visita_a', '')} "
            msg += f"te invita a {data_cel_msj.get('ubicacion', '')} y creo un pase para ti."
            msg += f" Completa tus datos de registro aquí: {data_cel_msj.get('link', '')}"
            mensaje = msg
        else:
            if account == 'milenium':
                get_pdf_url = self.get_pdf(data_cel_msj.get('qr_code', ''), template_id=553)
                get_pdf_url = get_pdf_url.get('data', '').get('download_url', '')
            else:
                get_pdf_url = self.get_pdf(data_cel_msj.get('qr_code', ''))
                get_pdf_url = get_pdf_url.get('data', '').get('download_url', '')
            msg = f"Estimado {data_cel_msj.get('nombre', '')}, {data_cel_msj.get('visita_a', '')}"

            if data_cel_msj.get('fecha_desde', '') and not data_cel_msj.get('fecha_hasta', ''):
                fecha_desde_format = fecha_desde.strftime("%d/%m/%Y a las %H:%M")
                msg += f", te invita a {data_cel_msj.get('ubicacion', '')} el {fecha_desde_format}."
            elif data_cel_msj.get('fecha_desde', '') and data_cel_msj.get('fecha_hasta', ''):
                fecha_desde_format = fecha_desde.strftime("%d/%m/%Y")
                fecha_hasta_format = fecha_hasta.strftime("%d/%m/%Y")
                msg += f", te invita a {data_cel_msj.get('ubicacion', '')} "
                msg += f"del {fecha_desde_format} al {fecha_hasta_format}."

            msg += f" Descarga tu pase: {get_pdf_url}"
            mensaje = msg
        phone_to = data_cel_msj.get('numero', '')
        res =self.lkf_api.send_sms(phone_to, mensaje, use_api_key=True)
        if res:
            return {'status_code':200}

    def check_out_all_users(self):
        match_query_visitas = {
            "deleted_at": {"$exists": False},
            "form_id": self.BITACORA_ACCESOS,
            f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.pase_entrada_fields['status_pase']}": {"$in": ["activo"]},
            f"answers.{self.bitacora_fields['status_visita']}": "entrada",
        }

        proyect_fields_visitas = {
            '_id': 1,
            'folio': f"$folio",
            'fecha_entrada': f"$answers.{self.mf['fecha_entrada']}",
            'estatus': f"$answers.{self.bitacora_fields['status_visita']}",
        }

        query_visitas = [
            {'$match': match_query_visitas},
            {'$project': proyect_fields_visitas},
        ]

        data = self.format_cr(self.cr.aggregate(query_visitas))

        lista_filtrada = []
        zona_horaria = pytz.timezone('America/Mexico_City')
        fecha_actual = datetime.now(zona_horaria)

        for item in data:
            fecha_entrada_sin_zona = datetime.strptime(item['fecha_entrada'], '%Y-%m-%d %H:%M:%S')
            fecha_entrada = zona_horaria.localize(fecha_entrada_sin_zona)

            diferencia = fecha_actual - fecha_entrada

            if diferencia.total_seconds() > 7200:
                lista_filtrada.append(item)

        if lista_filtrada:
            res = self.set_checkout_all_users(lista_filtrada)
        else:
            res = 'No hay registros para hacer checkout...'
        return res

    def set_checkout_all_users(self, data):
        folio_list = []
        for item in data:
            folio_list.append(item['folio'])

        tz_mexico = pytz.timezone('America/Mexico_City')
        now = datetime.now(tz_mexico)
        fecha_hora_str = now.strftime("%Y-%m-%d %H:%M:%S")
        duration = '02:00:00'
        answers = {
            f"{self.bitacora_fields['status_visita']}":'salida',
            f"{self.mf['fecha_salida']}":fecha_hora_str,
            f"{self.mf['duracion']}":duration,
        }

        response = self.lkf_api.patch_multi_record( answers=answers, form_id=self.BITACORA_ACCESOS, folios=folio_list)
        return response

    def create_enviar_msj_pase(self, folio=None):
        access_pass={"enviar_correo": ["enviar_sms"]}
        res_update= self.update_pass(access_pass=access_pass, folio=folio)
        return res_update

    def create_enviar_correo(self, folio=None, envio=[]):
        # TODO: Cambiar el front
        if "enviar_correo" in envio or "enviar_sms" in envio:
            access_pass={"enviar_correo": envio}
        else:
            access_pass={"enviar_correo_pre_registro": envio}
        res_update= self.update_pass(access_pass=access_pass, folio=folio)
        return res_update

    def create_failure(self, data_failures):
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_FALLAS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de fallas",
                    "Action": "create_failure",
                    "File": "accesos/app.py"
                }
            },
        })
        #---Define Answers
        answers = {}
        for key, value in data_failures.items():
            if key == 'falla_ubicacion' or key == 'falla_caseta':
                if data_failures['falla_ubicacion'] and not data_failures['falla_caseta']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_ubicacion']:data_failures['falla_ubicacion']}
                elif data_failures['falla_caseta'] and not data_failures['falla_ubicacion']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_caseta']:data_failures['falla_caseta']}
                elif data_failures['falla_caseta'] and data_failures['falla_ubicacion']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_ubicacion']:data_failures['falla_ubicacion'],
                    self.fallas_fields['falla_caseta']:data_failures['falla_caseta']}
            elif key == 'falla' or key== 'falla_objeto_afectado':
                answers[self.fallas_fields['falla_catalog']] = {self.fallas_fields['falla']:data_failures['falla'],
                self.fallas_fields['falla_subconcepto']:data_failures['falla_objeto_afectado']}
            elif key == 'falla_reporta_nombre':
                answers[self.fallas_fields['falla_reporta_catalog']] = {self.fallas_fields['falla_reporta_nombre']:value}
            elif key == 'falla_responsable_solucionar_nombre':
                answers[self.fallas_fields['falla_responsable_solucionar_catalog']] = {self.fallas_fields['falla_responsable_solucionar_nombre']:value}
            elif key == 'falla_grupo_seguimiento':
                seg = data_failures.get('falla_grupo_seguimiento',[])
                if seg:
                    seg_list = []
                    for item in seg:
                        print("item", item)
                        seg_list.append(
                            {
                                self.fallas_fields['falla_accion_realizada']:item.get('accion_correctiva_incidencia',''),
                                self.fallas_fields['falla_personas_involucradas']: item.get('incidencia_personas_involucradas',''),
                                self.fallas_fields['falla_evidencia_solucion']:item.get('incidencia_evidencia_solucion',''),
                                self.fallas_fields['falla_documento_solucion']: item.get('incidencia_documento_solucion',''),
                                self.fallas_fields['falla_fecha_seguimiento']:item.get('fecha_inicio_seg',''),
                                self.fallas_fields['falla_tiempo_transcurrido']:item.get('tiempo_transcurrido', '')
                            }
                        )
                    answers.update({self.fallas_fields['falla_grupo_seguimiento']:seg_list})
            else:
                answers.update({f"{self.fallas_fields[key]}":value})
        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    def create_incidence(self, data_incidences):
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_INCIDENCIAS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de incidencias",
                    "Action": "create_incidence",
                    "File": "accesos/app.py"
                }
            },
        })
        if data_incidences.get('record_id'):
            metadata.update({
                "id": data_incidences.pop('record_id')
            })
        #---Define Answers
        answers = {}
        answers[self.incidence_fields['incidencia_catalog']]={}
        answers[self.incidence_fields['estatus']]="abierto"
        for key, value in data_incidences.items():
            if key == 'categoria':
                answers[self.incidence_fields['incidencia_catalog']].update({
                    self.incidence_fields['categoria']:data_incidences['categoria']
                })
            elif key == 'sub_categoria':
                answers[self.incidence_fields['incidencia_catalog']].update({
                    self.incidence_fields['sub_categoria']: data_incidences['sub_categoria']
                })
            elif key in ('incidencia', 'incidente'):
                answers[self.incidence_fields['incidencia_catalog']].update({
                    self.incidence_fields['incidencia']: data_incidences.get('incidencia') or data_incidences.get('incidente')
                })

            elif key == 'ubicacion_incidencia' or key == 'area_incidencia':
                if data_incidences['ubicacion_incidencia'] and not data_incidences['area_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:data_incidences['ubicacion_incidencia']}
                elif data_incidences['area_incidencia'] and not data_incidences['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['area_incidencia']:data_incidences['area_incidencia']}
                elif data_incidences['area_incidencia'] and data_incidences['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:data_incidences['ubicacion_incidencia'],
                    self.incidence_fields['area_incidencia']:data_incidences['area_incidencia']}
            elif key == 'reporta_incidencia':
                answers[self.incidence_fields['reporta_incidencia_catalog']] = {self.incidence_fields['reporta_incidencia']:value}
            elif key == 'personas_involucradas_incidencia':
                personas = data_incidences.get('personas_involucradas_incidencia',[])
                if personas:
                    personas_list = []
                    for c in personas:
                        personas_list.append(
                            {
                                self.incidence_fields['nombre_completo']:c.get('nombre_completo',""),
                                self.incidence_fields['puesto']:c.get('puesto',""),
                                self.incidence_fields['rol'] :c.get('rol',"").lower().replace(" ","_"),
                                self.incidence_fields['sexo'] :c.get('sexo',"").lower().replace(" ","_"),
                                self.incidence_fields['grupo_etario'] :c.get("grupo_etario").lower().replace(" ","_"),
                                self.incidence_fields['atencion_medica'] :c.get('atencion_medica',"").lower(),
                                self.incidence_fields['retenido'] :c.get('retenido',"").lower(),
                                self.incidence_fields['comentarios'] :c.get('comentarios',"")
                            }
                        )
                    answers.update({self.incidence_fields['personas_involucradas_incidencia']:personas_list})
            elif key == 'acciones_tomadas_incidencia':
                acciones = data_incidences.get('acciones_tomadas_incidencia',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.incidence_fields['acciones_tomadas']:c.get('acciones_tomadas',""),
                                self.incidence_fields['llamo_a_policia'] :c.get('llamo_a_policia',""),
                                self.incidence_fields['autoridad'] :c.get('autoridad','').lower().replace(" ", "_"),
                                self.incidence_fields['numero_folio_referencia'] :c.get('numero_folio_referencia',""),
                                self.incidence_fields['responsable'] :c.get('responsable',""),
                            }
                        )
                    answers.update({self.incidence_fields['acciones_tomadas_incidencia']:acciones_list})
            elif key == 'seguimientos_incidencia':
                seg = data_incidences.get('seguimientos_incidencia',[])
                if seg:
                    seg_list = []
                    for c in seg:
                        seg_list.append(
                            {
                                self.incidence_fields['accion_correctiva_incidencia']:c.get('accion_correctiva_incidencia',""),
                                self.incidence_fields['incidencia_personas_involucradas'] :c.get('incidencia_personas_involucradas',""),
                                self.incidence_fields['fecha_inicio_seg'] :c.get('fecha_inicio_seg',""),
                                self.incidence_fields['tiempo_transcurrido'] : c.get('tiempo_transcurrido',"12 horas"),
                                self.incidence_fields['incidencia_documento_solucion'] :c.get('incidencia_documento_solucion'),
                                self.incidence_fields['incidencia_evidencia_solucion'] :c.get('incidencia_evidencia_solucion')
                            }
                        )
                    answers.update({self.incidence_fields['seguimientos_incidencia']:seg_list})
            elif key == 'afectacion_patrimonial_incidencia':
                ap = data_incidences.get('afectacion_patrimonial_incidencia',[])
                if ap:
                    ap_list = []
                    for c in ap:
                        ap_list.append(
                            {
                                self.incidence_fields['tipo_afectacion']:c.get('tipo_afectacion',"").lower().replace(" ","_"),
                                self.incidence_fields['descripcion_afectacion']:c.get('descripcion_afectacion',""),
                                self.incidence_fields['estatus_afectacion']:c.get('estatus_afectacion',"").lower().replace(" ", "_"),
                                self.incidence_fields['monto_estimado'] :c.get('monto_estimado',""),
                                self.incidence_fields['duracion_estimada'] :c.get('duracion_estimada',""),
                                self.incidence_fields['evidencia'] :c.get('evidencia'),
                                self.incidence_fields['documento'] :c.get('documento')
                            }
                        )
                        print("LISTA",ap_list)
                    answers.update({self.incidence_fields['afectacion_patrimonial_incidencia']:ap_list})
            elif key == 'datos_deposito_incidencia':
                depositos = data_incidences.get('datos_deposito_incidencia',[])
                if depositos:
                    depositos_list = []
                    for c in depositos:
                        depositos_list.append(
                            {
                                self.incidence_fields['tipo_deposito']:c.get('tipo_deposito',"").lower().replace(" ","_"),
                                self.incidence_fields['cantidad'] :c.get('cantidad',""),
                                self.incidence_fields['origen'] :c.get('origen',"")
                            }
                        )
                    answers.update({self.incidence_fields['datos_deposito_incidencia']:depositos_list})
            elif key == 'tags':
                tags = data_incidences.get('tags',[])
                if tags:
                    tag_list = []
                    for c in tags:
                        tag_list.append(
                            {
                                self.incidence_fields['tag']:c,
                            }
                        )
                    answers.update({self.incidence_fields['tags']:tag_list})
            elif key == 'prioridad_incidencia':
                answers[self.incidence_fields['prioridad_incidencia']] = f"{value}".lower()
            elif key == 'color_piel':
                answers[self.incidence_fields['color_piel']] =  f"{value}".lower().replace(" ", "_")
            else:
                answers.update({f"{self.incidence_fields[key]}":value})
        # print("RESPUESTAS", simplejson.dumps(answers, indent=4))
        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    def create_note(self, location, area, data_notes):
        '''
        '''
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.ACCESOS_NOTAS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de notas",
                    "Action": "Create Note",
                    "File": "accesos/app.py"
                }
            },
        })
        #---Define Answers
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        answers = {
            f"{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}":{
                self.f['location']:location,
                self.f['area']:area
            },
            f"{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}":{
                self.f['worker_name']:employee['worker_name'],
            }
                }
        #----Assign Values Keys
        for key, value in data_notes.items():
            if key == 'note_comments':
                answers[self.notes_fields['note_comments_group']] = answers.get(self.notes_fields['note_comments_group'],[])
                for comment in value:
                    answers[self.notes_fields['note_comments_group']].append({self.notes_fields['note_comments']:comment})
            elif  key == 'note_booth':
                answers[self.notes_fields['note_catalog_booth']] = {self.notes_fields['note_booth']:value}
            elif  key == 'note_guard':
                answers[self.notes_fields['note_catalog_guard']] = {self.notes_fields['note_guard']:value}
            else:
                answers.update({f"{self.notes_fields[key]}":value})
        #----Assign Time
        timezone = employee.get('cat_timezone', employee.get('timezone', 'America/Monterrey'))

        fecha_hora_str =self.today_str(timezone, date_format='datetime')
        answers.update({f"{self.notes_fields['note_open_date']}":fecha_hora_str})
        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    def _get_ics_file(self, meetings=[]):
        _logger = logging.getLogger(__name__)

        """Returns iCalendar file for the event invitation.
        :param meetings: List of meetings (each meeting is a dictionary with the required fields).
        :returns: A dict of .ics file content for each meeting.
        """
        result = {}

        def ics_datetime(idate, allday=False, tz_name='UTC'):
            if idate:
                tz = pytz.timezone(tz_name)
                if allday:
                    return idate
                else:
                    return tz.localize(idate)
            return False

        try:
            import vobject
        except ImportError:
            _logger.warning("The `vobject` Python module is not installed, so iCal file generation is unavailable. Please install the `vobject` Python module")
            return result

        for meeting in meetings:
            cal = vobject.iCalendar()

            cal.add('method').value = 'REQUEST'

            event = cal.add('vevent')

            if not meeting.get("start") or not meeting.get("stop"):
                raise ValueError("First you have to specify the date of the invitation.")

            event.add('created').value = ics_datetime(datetime.now())
            event.add('dtstart').value = ics_datetime(meeting["start"], meeting.get("allday", False), tz_name='America/Mexico_City')
            event.add('dtend').value = ics_datetime(meeting["stop"], meeting.get("allday", False), tz_name='America/Mexico_City')
            event.add('summary').value = meeting["name"]
            if meeting.get("description"):
                event.add('description').value = meeting["description"]
            if meeting.get("location"):
                location_value = meeting["location"]
                if isinstance(location_value, list):
                    location_value = self.format_ubicaciones_to_google_pass(location_value)
                event.add('location').value = location_value
            if meeting.get("rrule"):
                event.add('rrule').value = meeting["rrule"]

            if meeting.get("alarm_ids"):
                for alarm in meeting["alarm_ids"]:
                    valarm = event.add('valarm')
                    interval = alarm["interval"]
                    duration = alarm["duration"]
                    trigger = valarm.add('TRIGGER')
                    trigger.params['related'] = ["START"]
                    if interval == 'days':
                        delta = timedelta(days=duration)
                    elif interval == 'hours':
                        delta = timedelta(hours=duration)
                    elif interval == 'minutes':
                        delta = timedelta(minutes=duration)
                    trigger.value = delta
                    valarm.add('DESCRIPTION').value = alarm.get("name", "Default Alarm")

            # Agregar organizador
            organizer = event.add('organizer')
            organizer.params['CN'] = [meeting['organizer_name']]
            organizer.value = f"MAILTO:{meeting['organizer_email']}"

            # Agregar los asistentes (attendees)
            for attendee_data in meeting.get("attendee_ids", []):
                attendee = event.add('attendee')
                attendee.value = "mailto:" + attendee_data.get("email", "")

                # Configuración de los parámetros de los asistentes
                attendee.params['CN'] = [attendee_data.get("name", "Unknown")]
                attendee.params['RS'] = ["OPT-PARTICIPANT"]
                attendee.params['CUTYPE'] = ["INDIVIDUAL"]
                attendee.params['ROLE'] = ["REQ-PARTICIPANT"]
                attendee.params['PARTSTAT'] = ["NEEDS-ACTION"]
                attendee.params['RSVP'] = ["TRUE"]

            result[meeting["id"]] = cal.serialize().encode('utf-8')

        return result

    def get_locations_address(self, list_locations=[]):
        # COMENTARIO
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.UBICACIONES,
            f"answers.{self.mf['ubicacion']}": {"$in": list_locations}
        }
        query = [
            {'$match': match_query},
            {'$project': {
                "_id": 0,
                "ubicacion": f"$answers.{self.mf['ubicacion']}",
                "direccion": f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.f['address_name']}",
                "geolocalizacion": f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.f['address_geolocation']}",
            }},
        ]
        res = self.format_cr(self.cr.aggregate(query))
        format_res = {}
        for item in res:
            format_res[item.get('ubicacion','')] = {
                'address': item.get('direccion', ''),
                'geolocation': item.get('geolocalizacion') or []
            }
        return format_res

    #---Folio del pase de entrada: PE/AAMMDD-consecutivo ----------------------
    #   AAMMDD es el dia de creacion (zona horaria de quien crea) y el
    #   consecutivo es global por cuenta, sin ceros, empezando en 1: sigue al
    #   mayor PE/AAMMDD-N que ya exista, borrados incluidos para no repetir.
    #   LinkaForm respeta el folio que se manda al crear y no deja cambiarlo
    #   despues. Riesgo aceptado: dos pases creados en el mismo instante en la
    #   misma cuenta pueden sacar el mismo numero. Los acompanantes no, porque
    #   reservan su bloque junto con el titular.
    FOLIO_PASE_PATRON = re.compile(r'^PE/\d{6}-(\d+)$')

    def ultimo_consecutivo_pase(self):
        """ Mayor consecutivo de los folios PE/AAMMDD-N de la forma de pases.
        Los numeros solo crecen, asi que basta con revisar los mas recientes. """
        query = [
            {'$match': {'form_id': self.PASE_ENTRADA, 'folio': {'$regex': r'^PE/\d{6}-\d+$'}}},
            {'$sort': {'_id': -1}},
            {'$limit': 100},
            {'$project': {'_id': 0, 'folio': 1}},
        ]
        mayor = 0
        for rec in self.cr.aggregate(query):
            coincide = self.FOLIO_PASE_PATRON.match(str(rec.get('folio', '')))
            if coincide:
                mayor = max(mayor, int(coincide.group(1)))
        return mayor

    def folios_pase(self, cantidad=1, timezone=None):
        """ Siguientes `cantidad` folios PE/AAMMDD-N, consecutivos entre si. """
        hoy = self.today_str(timezone or self.timezone or 'America/Monterrey', date_format='date')
        aammdd = f"{hoy[2:4]}{hoy[5:7]}{hoy[8:10]}"
        inicio = self.ultimo_consecutivo_pase() + 1
        return [f"PE/{aammdd}-{inicio + i}" for i in range(max(int(cantidad or 0), 0))]

    def create_access_pass(self, access_pass):
        """
        Crea pase de accesoo

        args:
        location (str): Ubicacion de donde se crea el paso
        access_pass (json): json con datos completos para generar el pase

        return:

        """
        #---Define Metadata
        print('-----------------------')
        metadata = self.lkf_api.get_metadata(form_id=self.PASE_ENTRADA)
        self.autorizado_por = ""
        metadata.update({
            "id":self.object_id(),
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de pase",
                    "Action": "create_access_pass",
                    "File": "accesos/app.py"
                }
            },
        })
        answers = {}
        ics_invitation = False
        #---Fecha que eligio el visitante (abajo se rellena con hoy si no viene):
        #   el pendiente de autorizacion solo la muestra si la trae.
        fecha_visita_elegida = access_pass.get('fecha_desde_visita') or ''

        campos_requeridos = ['ubicaciones', 'perfil_pase', 'visita_a']
        faltantes = [campo for campo in campos_requeridos if not access_pass.get(campo)]
        if faltantes:
            raise self.LKFException({
                'msg': f"Faltan campos requeridos: {', '.join(faltantes)}.",
                'status_code': 400,
            })

        record_id = metadata['id']

        #---El pase puede ser para varias ubicaciones, se suman los requerimientos
        #   de todas para cumplir con el minimo de cada una.
        try:
            requerimientos = self.get_requerimientos_ubicaciones(access_pass.get('ubicaciones', []))
        except Exception as e:
            print(f"DEBUG REQUERIMIENTOS ERROR: {e}")
            requerimientos = ['fotografia',]
        requerimientos = self.apply_habilitar_overrides(access_pass, requerimientos)

        link_info = access_pass.get('link', "")

        if link_info:
            docs = self.get_docs_pase_link(requerimientos, link_info.get('docs', []))
            link_pass= f"{link_info['link']}?id={record_id}&user={self.user.get('parent_id')}&docs={docs}"
            answers[self.pase_entrada_fields['link']] = link_pass
        lkf_qr = generar_qr.LKF_QR(self.settings)

        qr_generado = lkf_qr.procesa_qr(
            record_id,
            f"qr_{record_id}",
            self.PASE_ENTRADA,
            img_field_id=self.pase_entrada_fields['qr_pase'] )

        answers[self.pase_entrada_fields['qr_pase']] = qr_generado
        #
        #---Define Answers
        perfil_pase = access_pass.get('perfil_pase', 'Visita General')
        user_data = self.lkf_api.get_user_by_id(self.user.get('user_id', self.user.get('id')))

        #TODO el timezone debiera de ser de quien crea el registro o de a quien se vista.
        #creo que se debe de poner una opcion advanzada para ajustar el tiemzone
        timezone = user_data.get('timezone','America/Monterrey')
        now_datetime =self.today_str(timezone, date_format='datetime')
        now_datetime_out = self.get_date_str(self.date_operation(now_datetime, '+', 8, 'hours'))
        # Setea personas vistadas
        answers[self.mf['grupo_visitados']] = []
        answers[self.mf['grupo_visitados']] = self.access_pass_vista_a(access_pass.get('visita_a',[]))

        ubicaciones = access_pass.get('ubicaciones')
        location = ubicaciones[0] if isinstance(ubicaciones, list) and ubicaciones else None

        answers[self.UBICACIONES_CAT_OBJ_ID] = {}

        ### Setting defaults
        access_pass['tipo_visita_pase'] = access_pass.get('tipo_visita_pase', 'fecha_fija')

        if not  access_pass.get('fecha_desde_visita') or access_pass['fecha_desde_visita'] == "":
            access_pass['fecha_desde_visita'] =  now_datetime

        if not access_pass.get('fecha_desde_hasta') or access_pass['fecha_desde_hasta'] == "":
            if access_pass.get('tipo_visita_pase') == 'fecha_fija':
                fecha_limite = access_pass.get('fecha_desde_visita', now_datetime)
                if isinstance(fecha_limite, datetime):
                    fecha_limite = fecha_limite.strftime('%Y-%m-%d')

                access_pass['fecha_desde_hasta'] = f"{fecha_limite[:10]} 23:59:59"
            else:
                ics_invitation = True
                access_pass['fecha_desde_hasta'] = now_datetime_out

        # accesos_ilimitados: el pase se guarda con limite 0 (sin limite de entradas).
        # Sin la bandera, un 0 o vacio sigue siendo 1 acceso como antes.
        if access_pass.pop('accesos_ilimitados', False):
            access_pass['config_limitar_acceso'] = 0
        elif not access_pass.get('config_limitar_acceso'):
            access_pass['config_limitar_acceso'] = 1

        answers[self.pase_entrada_fields['acompanantes']]= access_pass.get('acompanantes', 0)
        answers[self.pase_entrada_fields['acompanantes_grupo']]= access_pass.get('acompanantes_grupo') or []
        answers[self.pase_entrada_fields['config_dia_de_acceso']] = access_pass.get('config_dia_de_acceso',"")
        answers[self.pase_entrada_fields['config_dias_acceso']] = access_pass.get('config_dias_acceso',"")
        answers[self.pase_entrada_fields['config_limitar_acceso']] = access_pass.get('config_limitar_acceso',1)
        answers[self.pase_entrada_fields['descripcion']] = access_pass.get('descripcion',"")
        answers[self.pase_entrada_fields['empresa_pase']] = access_pass.get('empresa',"")
        answers[self.pase_entrada_fields['enviar_correo_pre_registro']] = access_pass.get("enviar_correo_pre_registro",[])
        answers[self.pase_entrada_fields['fecha_desde_visita']] = access_pass.get('fecha_desde_visita',now_datetime)
        answers[self.pase_entrada_fields['fecha_desde_hasta']] = access_pass.get('fecha_desde_hasta',now_datetime_out)
        answers[self.pase_entrada_fields['habilitar_vehiculo']]= access_pass.get('habilitar_vehiculo', 'no')
        #---Toggle "Activar pase por defecto" de pase-entrada; si no viene, "no"
        answers[self.pase_entrada_fields['auto_activacion']] = access_pass.get('auto_activacion', 'no')
        #---Vehiculos/equipos capturados desde la creacion (pase-entrada con
        #   "Activar pase por defecto"); vacios no se guardan.
        grupo_vehiculos = self._answers_vehiculos_pase(access_pass.get('grupo_vehiculos'))
        if grupo_vehiculos:
            answers[self.mf['grupo_vehiculos']] = grupo_vehiculos
        grupo_equipos = self._answers_equipos_pase(access_pass.get('grupo_equipos'))
        if grupo_equipos:
            answers[self.mf['grupo_equipos']] = grupo_equipos
        #---Sin default: si el pase no dice nada, que decida la config de la ubicacion
        #   (ver apply_habilitar_overrides), no forzar 'no' que la exentaria siempre.
        if access_pass.get('habilitar_fotografia') is not None:
            answers[self.pase_entrada_fields['habilitar_fotografia']] = access_pass.get('habilitar_fotografia')
        if access_pass.get('habilitar_identificacion') is not None:
            answers[self.pase_entrada_fields['habilitar_identificacion']] = access_pass.get('habilitar_identificacion')
        answers[self.pase_entrada_fields['tipo_visita_pase']] = access_pass.get('tipo_visita_pase','fecha_fija')
        #---Hora de entrada opcional de los pases de rango: se valida en cada dia del rango
        hora_entrada_pase = access_pass.get('hora_entrada_pase')
        if (access_pass.get('tipo_visita_pase') == 'rango_de_fechas' and hora_entrada_pase
                and self._forma_pase_tiene_campo(self.pase_entrada_fields['hora_entrada_pase'])):
            answers[self.pase_entrada_fields['hora_entrada_pase']] = hora_entrada_pase
        # answers[self.pase_entrada_fields['fecha_fija']] = access_pass.get('fechaFija',now_datetime)
        answers[self.pase_entrada_fields['status_pase']] = access_pass.get('status_pase',"").lower()
        answers[self.pase_entrada_fields['tema_cita']] = access_pass.get('tema_cita',access_pass.get('motivo',"") )
        answers[self.pase_entrada_fields['tipo_visita']] = 'alta_de_nuevo_visitante'
        answers[self.pase_entrada_fields['walkin_nombre']] = access_pass.get('nombre')
        answers[self.pase_entrada_fields['walkin_email']] = access_pass.get('email', '')
        answers[self.pase_entrada_fields['walkin_empresa']] = access_pass.get('empresa')
        answers[self.pase_entrada_fields['walkin_fotografia']] = access_pass.get('foto')
        answers[self.pase_entrada_fields['walkin_identificacion']] = access_pass.get('identificacion')
        answers[self.pase_entrada_fields['walkin_telefono']] = access_pass.get('telefono', '')
        # answers[self.pase_entrada_fields['conservar_datos_por']]= access_pass.get('conservar_datos_por', '')
        created_from = access_pass.get('created_from')
        if created_from == 'app':
            created_from = 'pase_de_entrada_app'
        elif created_from == 'web':
            created_from = 'pase_de_entrada_web'
        elif created_from == 'nueva_visita':
            created_from = 'nueva_visita'
        elif created_from == 'auto_registro':
            created_from = 'auto_registro'
        else:
            created_from = 'nueva_visita'

        if created_from:
            answers[self.pase_entrada_fields['creado_desde']] = created_from

        if access_pass.get('ubicaciones'):
            ubicaciones = access_pass.get('ubicaciones',[])
            if isinstance(ubicaciones, str):
                ubicaciones = [ubicaciones, ]
            address_list = self.get_locations_address(list_locations=ubicaciones)
            if ubicaciones:
                ubicaciones_list = []
                for ubi in ubicaciones:
                    ubicaciones_list.append(
                        {
                            self.pase_entrada_fields['ubicacion_cat']: {
                                self.mf["ubicacion"]: ubi,
                                self.mf["direccion"]: [address_list.get(ubi, {}).get('address', '')],
                                self.f["address_geolocation"]: address_list.get(ubi, {}).get('geolocation', [])
                            }
                        }
                    )
                    if not access_pass.get('address'):
                        access_pass['address'] = address_list.get(ubi, {})
                answers.update({self.pase_entrada_fields['ubicaciones']:ubicaciones_list})

        if access_pass.get('comentarios'):
            comm = access_pass.get('comentarios',[])
            if comm:
                comm_list = []
                for c in comm:
                    comm_list.append(
                        {
                            self.pase_entrada_fields['comentario_pase']:c.get('comentario_pase'),
                            self.pase_entrada_fields['tipo_comentario'] :c.get('tipo_comentario').lower()
                        }
                    )
                answers.update({self.pase_entrada_fields['grupo_instrucciones_pase']:comm_list})

        if access_pass.get('todas_las_areas'):
            answers[self.pase_entrada_fields['todas_las_areas']]='sí'
            todas_areas = []
            for location in access_pass.get('ubicaciones', []):
                areas = self.get_areas_by_location(location)
                if isinstance(areas, list):
                    for area in areas:
                        todas_areas.append({
                            "nombre_area": area,
                            "commentario_area": ""
                        })
            access_pass["areas"] = todas_areas

        if access_pass.get('areas'):
            areas = access_pass.get('areas',[])
            if areas:
                areas_list = []
                for c in areas:
                    areas_list.append(
                        {
                            self.pase_entrada_fields['commentario_area']:c.get('commentario_area'),
                            self.pase_entrada_fields['area_catalog_normal'] :{self.mf['nombre_area']: c.get('nombre_area')}
                        }
                    )
                answers.update({self.pase_entrada_fields['grupo_areas_acceso']:areas_list})


        #--Condiciones de Servicio
        if access_pass.get('conservar_datos_por'):
            answers[self.mf['conservar_datos_por']] = access_pass.get('conservar_datos_por','').replace(' ', '_');

        if access_pass.get('acepto_aviso_privacidad'):
            if access_pass.get('acepto_aviso_privacidad') == 'true':
                answers[self.mf['acepto_aviso_privacidad']] = 'sí'

        if access_pass.get('acepto_reglas_ingreso'):
            if access_pass.get('acepto_reglas_ingreso') == 'true':
                answers[self.pase_entrada_fields['acepto_aviso_datos_personales']] = 'sí'


        if access_pass.get('condiciones_descripcion_mostrado'):
            answers[self.pase_entrada_fields['condiciones_de_servicio']] = access_pass.get('descripcion_condiciones_servicio','')
        
        if access_pass.get('condiciones_documento_mostrado'):
            print('---------------')
            print('Documento',access_pass.get('urls_documentos_reglas_ingreso'))
            print('---------------')
            answers[self.pase_entrada_fields['documento_de_condiciones_de_servicio']] = access_pass.get('urls_documentos_reglas_ingreso')
        
        if access_pass.get('condiciones_video_mostrado'):
            answers[self.pase_entrada_fields['url_de_condiciones_de_servicio']] = access_pass.get('url_video_condiciones')


        # Perfil de Pase
        answers[self.CONFIG_PERFILES_OBJ_ID] = {
            self.mf['nombre_perfil'] : perfil_pase
        }
        if answers[self.CONFIG_PERFILES_OBJ_ID].get(self.mf['nombre_permiso']) and \
           type(answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']]) == str:
            answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']] = [answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']],]

        # Revisa si el pase contiene un grupo o forma parte de un grupo.

        #---Valor
        # Crea invitacion de calendario
        if created_from in ('pase_de_entrada_app', 'pase_de_entrada_web') or True:
            answers.update(self.access_pass_create_ics(access_pass, answers, ics_invitation))
            #TODO FLUJO DE AUTORIZACION DE PASES: nueva_visita y web/app se
            #   auto-autorizan con quien crea el pase (el empleado que invita
            #   ya lo esta avalando); eso permite que web/app pasen a activo
            #   solos cuando el visitante complete su foto/identificacion via
            #   el link (update_pass vuelve a evaluar el status). auto_registro
            #   NO se auto-autoriza, por eso cae en por_autorizar en vez de
            #   activo aunque ya traiga foto/identificacion reales.
            if created_from != 'auto_registro':
                answers[self.pase_entrada_fields['catalago_autorizado_por']] = self.autorizar_pase_acceso(answers)


        #---nueva_visita (ya autorizado arriba) y auto_registro (sin autorizar,
        #   por eso cae en por_autorizar si ya esta completo) se evaluan normal.
        #   web/app siempre arrancan en proceso, para compartir el link y que el
        #   visitante agregue su foto/identificacion; update_pass vuelve a
        #   evaluar access_pass_set_status cuando el visitante completa esos datos.
        #   Excepcion: si el admin manda habilitar_fotografia/habilitar_identificacion
        #   explicito desde el front, se evalua normal para permitir que el pase
        #   quede activo directo cuando ya no haya requerimientos pendientes.
        admin_override_habilitar = (
            access_pass.get('habilitar_fotografia') is not None or
            access_pass.get('habilitar_identificacion') is not None
        )
        #---Auto activacion (toggle "Activar pase por defecto" de pase-entrada):
        #   con "sí" el pase nace activo y pasa por encima de los requerimientos
        #   de foto/identificacion (ver _status_auto_activacion). Sin la key o
        #   con "no" se sigue el flujo normal de abajo.
        status_auto = self._status_auto_activacion(answers, requerimientos=requerimientos)
        if status_auto:
            answers[self.pase_entrada_fields['status_pase']] = status_auto
        elif created_from in ('nueva_visita', 'auto_registro') or (
                created_from in ('pase_de_entrada_app', 'pase_de_entrada_web') and admin_override_habilitar):
            answers[self.pase_entrada_fields['status_pase']] = self.access_pass_set_status(
                answers, requerimientos=requerimientos)
        else:
            answers[self.pase_entrada_fields['status_pase']] = 'proceso'

        telefono_valor = access_pass.get('telefono', '')
        #---auto_registro (formulario publico por URL) acepta 10 digitos o con
        #   lada, porque ese front manda el telefono con prefijo como web/app.
        telefono_pattern = r'(\+\d{1,3})?\d{10}' if created_from == 'auto_registro' else r'\+\d{1,3}\d{10}'
        if telefono_valor and not re.fullmatch(telefono_pattern, telefono_valor):
            raise self.LKFException({
                'msg': 'El telefono debe contener exactamente 10 digitos, sin letras ni simbolos.',
                'status_code': 400,
            })

        fecha_visita_check = access_pass['fecha_desde_visita']
        if isinstance(fecha_visita_check, datetime):
            fecha_visita_check = fecha_visita_check.strftime('%Y-%m-%d')
        fecha_visita_pasada = fecha_visita_check[:10] < now_datetime[:10]

        if answers[self.pase_entrada_fields['status_pase']] == 'vencido' or fecha_visita_pasada:
            raise self.LKFException({
                'msg': 'No se puede crear un pase con fecha de visita en el pasado.',
                'status_code': 400,
            })

        acompanantes = answers.get(self.pase_entrada_fields['acompanantes'], 0)
        acompanantes_grupo = answers.get(self.pase_entrada_fields['acompanantes_grupo'], [])
        if acompanantes_grupo and len(acompanantes_grupo) > int(acompanantes or 0):
            raise self.LKFException({
                'msg': (
                    f"El número de acompañantes en la lista ({len(acompanantes_grupo)}) "
                    f"excede el permitido para este pase ({acompanantes}). "
                    f"Por favor ajusta la lista o incrementa el número de acompañantes."
                ),
                'status_code': 400,
            })

        #---Folio PE/AAMMDD-N: el titular toma el primero y sus acompanantes los
        #   siguientes, reservados aqui para que no choquen entre si.
        folios = self.folios_pase(1 + len(acompanantes_grupo or []), timezone)
        metadata['folio'] = folios[0]

        metadata.update({'answers':answers})
        res = self.lkf_api.post_forms_answers(metadata)
        print('res=',res)
        if res.get('status_code') in (200, 201):
            parent_id = res.get('json', {}).get('id')
            if link_info:
                res.setdefault('json', {})['link'] = link_pass
            if acompanantes_grupo and len(acompanantes_grupo) > 0 and parent_id:
                self.create_multiple_pass_threads(answers, acompanantes_grupo, parent_id,
                    requerimientos=requerimientos, folios=folios[1:])
            if created_from == 'auto_registro':
                res.setdefault('json', {})['autorizacion'] = self._notificar_autorizacion_auto_registro(
                    parent_id or record_id, answers, fecha_visita_elegida, location)
        return res

    def _notificar_autorizacion_auto_registro(self, pase_id, answers, fecha_visita='', ubicacion=''):
        """ Pase de auto registro en por_autorizar: pendiente al inbox de la persona
        visitada. Si no se encontro su usuario regresa el aviso para el visitante. """
        aviso_no_encontrada = ('No encontramos a la persona que visitas, por eso no le pudimos '
                               'avisar. Tu registro quedo guardado; avisa en caseta a quien vienes a ver.')
        if not self.visitados_user_ids(answers):
            return {'notificado': False, 'aviso': aviso_no_encontrada}
        if answers.get(self.pase_entrada_fields['status_pase']) != 'por_autorizar':
            return {'notificado': False, 'aviso': ''}
        if isinstance(fecha_visita, datetime):
            fecha_visita = fecha_visita.strftime('%Y-%m-%d %H:%M:%S')
        folio = ''
        try:
            folio = (self.get_record_by_id(pase_id) or {}).get('folio', '')
        except Exception as e:
            print(f'Warning: no se pudo leer el folio del pase {pase_id}: {e}')
        enviados = self.enviar_autorizacion_inbox(pase_id, answers, folio=folio,
            fecha_visita=fecha_visita, ubicacion=ubicacion)
        if not enviados:
            return {'notificado': False,
                    'aviso': 'No pudimos avisar a la persona que visitas; avisa en caseta a quien vienes a ver.'}
        self._push_autorizacion_auto_registro(pase_id, answers, enviados, folio, fecha_visita, ubicacion)
        return {'notificado': True, 'aviso': ''}

    def _push_autorizacion_auto_registro(self, pase_id, answers, user_ids, folio='', fecha_visita='', ubicacion=''):
        """ Push a quien ya tiene el pendiente en su inbox. Si falla, el pendiente
        ya quedo: solo se registra en el log. """
        try:
            hora = fecha_visita[11:16] if isinstance(fecha_visita, str) else ''
            partes = [
                answers.get(self.pase_entrada_fields['walkin_nombre']) or '',
                answers.get(self.pase_entrada_fields['tema_cita']) or '',
                ubicacion or '',
                hora,
            ]
            resultado = self.enviar_push(
                user_ids, 'Visita por autorizar', ' · '.join(p for p in partes if p),
                {'type': self.AUTORIZACION_INBOX_TYPE, 'doc_id': str(pase_id), 'folio': folio or ''},
            )
        except Exception as e:
            resultado = {'errores': [str(e)]}
        print(f'Push del pase {pase_id} por autorizar: {resultado}')
        return resultado


    def _archivos_pase(self, archivos):
        """ Foto/identificacion de un acompañante como las acepta LinkaForm: el
        front las manda con file_name "foto"/"identificacion" (sin extension) y
        LinkaForm las rechaza ("El nombre del archivo no es valido"); en ese
        caso se usa el nombre del final de la URL. Sin archivos regresa None. """
        res = []
        for archivo in archivos or []:
            if not isinstance(archivo, dict) or not archivo.get('file_url'):
                continue
            file_url = archivo['file_url']
            file_name = archivo.get('file_name') or ''
            if '.' not in file_name:
                file_name = file_url.split('?')[0].rstrip('/').rsplit('/', 1)[-1]
            res.append({'file_name': file_name, 'file_url': file_url})
        return res or None

    def create_multiple_pass_threads(self, answers, acompanantes_grupo, parent_id, requerimientos=None, folios=None):
        """
        Creates individual passes for each member of acompanantes_grupo in parallel threads.
        Pops acompanantes_grupo from child answers to avoid recursion.
        Links each child to the parent via url_padre, then updates the parent with all url_hijo.
        folios: folio PE/AAMMDD-N de cada acompanante, en el orden del grupo. Si no
        vienen (ej. acompanantes agregados al editar) se reservan aqui, antes de
        lanzar los threads, para que no choquen entre si.
        """
        if not folios or len(folios) < len(acompanantes_grupo):
            folios = self.folios_pase(len(acompanantes_grupo))
        parent_url = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{parent_id}"
        def create_single_pass(acompanante, parent_id, folio):
            record_id = self.object_id()
            pass_answers = deepcopy(answers)
            pass_answers.pop(self.pase_entrada_fields['acompanantes_grupo'], None)
            pass_answers.pop(self.pase_entrada_fields['acompanantes'], None)
            pass_answers.pop(self.pase_entrada_fields['qr_pase'], None)
            pass_answers.pop(self.mf['codigo_qr'], None)
            pass_answers[self.mf['nombre_pase']] = acompanante.get('nombre', '')
            # pass_answers[self.pase_entrada_fields['link']] = pass_answers[self.pase_entrada_fields['link']].replace(parent_id, record_id)
            pass_answers[self.pase_entrada_fields['link']] = pass_answers[self.pase_entrada_fields['link']].replace(str(parent_id), str(record_id))
            pass_answers[self.pase_entrada_fields['email']] = acompanante.get('email', '')
            pass_answers[self.mf['telefono_pase']] = acompanante.get('telefono', '')
            #---Foto e identificacion son las del acompanante, no las del titular
            #   (venian en la copia de answers). Van antes del status: la auto
            #   activacion puede pedirlas. Sin archivo va None, igual que en el
            #   titular: LinkaForm no acepta una lista vacia en estos campos.
            pass_answers[self.pase_entrada_fields['walkin_fotografia']] = self._archivos_pase(acompanante.get('foto'))
            pass_answers[self.pase_entrada_fields['walkin_identificacion']] = self._archivos_pase(acompanante.get('identificacion'))
            pass_answers[self.pase_entrada_fields['url_padre']] = parent_url
            #---El status no se hereda del titular, el acompanante puede venir sin
            #   datos para que el invitado los complete despues. Misma regla que
            #   en la creacion del titular: nueva_visita/auto_registro se evaluan
            #   normal, web/app siempre arrancan en proceso.
            #   Si el titular trae auto activacion (se hereda en pass_answers), el
            #   acompanante queda activo solo si ya trae nombre; si no, en proceso.
            status_auto = self._status_auto_activacion(pass_answers, requerimientos=requerimientos)
            if status_auto:
                pass_answers[self.pase_entrada_fields['status_pase']] = status_auto
            elif pass_answers.get(self.pase_entrada_fields['creado_desde']) in ('nueva_visita', 'auto_registro'):
                pass_answers[self.pase_entrada_fields['status_pase']] = self.access_pass_set_status(
                    pass_answers, requerimientos=requerimientos)
            else:
                pass_answers[self.pase_entrada_fields['status_pase']] = 'proceso'

            metadata = self.lkf_api.get_metadata(form_id=self.PASE_ENTRADA)
            metadata.update({
                "id": record_id,
                "folio": folio,
                "properties": {
                    "device_properties": {
                        "System": "Script",
                        "Module": "Accesos",
                        "Process": "Creación de pase grupo",
                        "Action": "create_multiple_pass_threads",
                        "File": "accesos/app.py"
                    }
                },
            })
            metadata.update({'answers': pass_answers})
            child_res = self.lkf_api.post_forms_answers(metadata)
            return child_res

        #---El url del hijo se guarda en la posicion que ocupa su acompanante en el
        #   grupo, no en el orden en que terminan los threads, si no se cruzan.
        url_by_index = {}
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(create_single_pass, acompanante, parent_id, folios[idx]): idx
                for idx, acompanante in enumerate(acompanantes_grupo)
            }
            for future in as_completed(futures):
                idx = futures[future]
                acompanante = acompanantes_grupo[idx]
                try:
                    result = future.result()
                    child_id = result.get('json', {}).get('id')
                    if child_id:
                        child_url = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{child_id}"
                        url_by_index[idx] = child_url
                    else:
                        print(f"Error creating pass for {acompanante.get('nombre')}: {str(result)[:500]}")
                except Exception as e:
                    print(f"Error creating pass for {acompanante.get('nombre')}: {e}")

        child_group = [
            {
                self.pase_entrada_fields['nombre_acompanante']: acompanante.get('nombre', ''),
                self.pase_entrada_fields['email_acompanante']: acompanante.get('email', ''),
                self.pase_entrada_fields['telefono_acompanante']: acompanante.get('telefono', ''),
                self.pase_entrada_fields['url_hijo']: url_by_index.get(idx, ''),
            }
            for idx, acompanante in enumerate(acompanantes_grupo)
        ]

        if child_group:
            self.cr.update_one(
                {'_id': ObjectId(parent_id)},
                {'$set': {f"answers.{self.pase_entrada_fields['acompanantes_grupo']}": child_group}}
            )
        return child_group



    def create_visita_autorizada(self, visita_autorizada_obj, pase_obj={}):
        pase_info = pase_obj
        #---Define Metadata
        metadata = self.lkf_api.get_metadata(form_id=self.VISITA_AUTORIZADA)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de visita autorizada",
                    "Action": "create_visita_autorizada",
                    "File": "accesos/app.py"
                }
            },
        })

        #---Define Answers
        answers = {}
        nombre_completo = visita_autorizada_obj.get('nombre_completo', '')
        curp = visita_autorizada_obj.get('curp', '')
        direccion = visita_autorizada_obj.get('direccion', '')
        nss = visita_autorizada_obj.get('nss', '')

        email = pase_info.get('email', '')
        telefono = pase_info.get('telefono', '')
        fotografia = pase_info.get('fotografia',[])
        identificacion = pase_info.get('identificacion',[])

        answers[self.mf['nombre_visita']] = nombre_completo
        answers[self.mf['curp']] = curp
        answers[self.mf['email_vista']] = email
        answers[self.mf['telefono_visita']] = telefono
        answers[self.mf['foto']] = fotografia
        answers[self.mf['identificacion']] = identificacion
        answers[self.mf['direccion_visita']] = direccion
        answers[self.mf['nss']] = nss

        metadata.update({'answers':answers})
        res = self.lkf_api.post_forms_answers(metadata)
        if res.get("status_code") ==200 or res.get("status_code")==201:
            print(res)
        else:
            print("Error al ejecutar el post_forms_answers en create_visita_autorizada")
        return res

    def format_seguimiento_fallas(self, data):
        res = []
        for r in data:
            row = {}
            row['falla_fecha_seguimiento'] = r.get(self.fallas_fields['falla_fecha_seguimiento'],'')
            row['falla_tiempo_transcurrido'] = r.get(self.fallas_fields['falla_tiempo_transcurrido'],'')
            row['falla_accion_realizada'] = r.get(self.fallas_fields['falla_accion_realizada'],'')
            row['falla_personas_involucradas'] = r.get(self.fallas_fields['falla_personas_involucradas'],'')
            row['falla_documento_solucion'] = r.get(self.fallas_fields['falla_documento_solucion'],'')
            row['falla_evidencia_solucion'] = r.get(self.fallas_fields['falla_evidencia_solucion'],'')
            res.append(row)
        return res

    def format_seguimiento_incidencias(self, data):
        res = []
        for r in data:
            row = {}
            row['accion_correctiva_incidencia'] = r.get(self.incidence_fields['accion_correctiva_incidencia'],'')
            row['incidencia_personas_involucradas'] = r.get(self.incidence_fields['incidencia_personas_involucradas'],'')
            row['fecha_inicio_seg'] = r.get(self.incidence_fields['fecha_inicio_seg'],'')
            row['tiempo_transcurrido'] = r.get(self.incidence_fields['tiempo_transcurrido'],'')
            row['incidencia_documento_solucion'] = r.get(self.incidence_fields['incidencia_documento_solucion'],'')
            row['incidencia_evidencia_solucion'] = r.get(self.incidence_fields['incidencia_evidencia_solucion'],'')
            res.append(row)
        return res

    def format_tags_incidencias(self, data):
        res = []
        for r in data:
            tag = r.get(self.incidence_fields['tag'], '')
            if tag:
                res.append(tag)
        return res

    def format_personas_involucradas(self, data):
        res = []
        for r in data:
            row = {}
            print("row", row)
            row['nombre_completo'] = r.get(self.incidence_fields['nombre_completo'],'')
            row['puesto'] = r.get(self.incidence_fields['puesto'],'')
            row['rol'] = (r.get(self.incidence_fields['rol']) or '').capitalize().replace("_", " ")
            row['sexo'] = (r.get(self.incidence_fields['sexo']) or '').capitalize().replace("_"," ")
            row['grupo_etario'] = (r.get(self.incidence_fields['grupo_etario'])or '').capitalize().replace("_"," ")
            row['atencion_medica'] = r.get(self.incidence_fields['atencion_medica'],'')
            row['retenido'] = r.get(self.incidence_fields['retenido'],'')
            row['comentarios'] = r.get(self.incidence_fields['comentarios'],'')
            res.append(row)
        return res

    def format_datos_deposito(self, data):
        res = []
        for r in data:
            row = {}
            row['tipo_deposito'] = r.get(self.incidence_fields['tipo_deposito'],'').title().replace('_', ' ')
            row['cantidad'] = r.get(self.incidence_fields['cantidad'],'')
            row['origen'] = r.get(self.incidence_fields['origen'],'')
            res.append(row)
        return res

    def format_acciones(self, data):
        res = []
        for r in data:
            row = {}
            row['acciones_tomadas'] = r.get(self.incidence_fields['acciones_tomadas'],'')
            row['llamo_a_policia'] = r.get(self.incidence_fields['llamo_a_policia'],'')
            row['autoridad'] = r.get(self.incidence_fields['autoridad'],'').capitalize().replace("_"," ")
            row['numero_folio_referencia'] = r.get(self.incidence_fields['numero_folio_referencia'],'')
            row['responsable'] = r.get(self.incidence_fields['responsable'],'')
            res.append(row)
        return res

    def format_afectacion_patrimonial(self, data):
        res = []
        for r in data:
            row = {}
            print("que tenemos", r)
            row['tipo_afectacion'] = r.get(self.incidence_fields['tipo_afectacion'],'').capitalize().replace("_"," ")
            row['descripcion_afectacion'] = r.get(self.incidence_fields['descripcion_afectacion'],'')
            row['monto_estimado'] = r.get(self.incidence_fields['monto_estimado'],'')
            row['estatus_afectacion'] = r.get(self.incidence_fields['estatus_afectacion'],'').capitalize().replace("_"," ")
            row['duracion_estimada'] = r.get(self.incidence_fields['duracion_estimada'],'')
            row['evidencia'] = r.get(self.incidence_fields['evidencia'],[])
            row['documento'] = r.get(self.incidence_fields['documento'],[])
            res.append(row)
        return res

    def format_comentarios(self, data):
        res = []
        for r in data:
            row = {}
            row['comentario'] = r.get(self.bitacora_fields['comentario'],'')
            row['tipo_comentario'] = r.get(self.bitacora_fields['tipo_comentario'],'').title()
            res.append(row)
        return res

    def format_equipos(self, data):
        res = []
        for r in data:
            row = {}
            row['modelo_articulo'] = r.get(self.mf['modelo_articulo'],'')
            row['marca_articulo'] = r.get(self.mf['marca_articulo'],'')
            row['numero_serie'] = r.get(self.mf['numero_serie'],'')
            row['nombre_articulo'] = r.get(self.mf['nombre_articulo'],'')
            row['tipo_equipo'] = r.get(self.mf['tipo_equipo'],'Computo').title()
            row['color_articulo'] = r.get(self.mf['color_articulo'],'').title()
            row['foto_equipo'] = r.get('foto_equipo', r.get(self.mf['foto_equipo'],[])) or []
            res.append(row)
        return res

    def format_gafete(self, data):
        res = []
        for r in data:
            row = {}
            row['_id'] = r.get('_id')
            row['ubicacion'] = r.get(self.f['location'])
            row['gafete_id'] = r.get(self.gafetes_fields['gafete_id'])
            row['status'] = r.get(self.mf['status_gafete'])
            row['area'] = r.get(self.f['area'])
            res.append(row)
        return res

    def format_lockers(self, data):
        res = []
        if not data:
            return res
        for r in data:
            row = {}
            row['_id'] = r.get('_id')
            row['ubicacion'] = r.get(self.f['location'])
            row['locker_id'] = r.get(self.mf['locker_id'])
            row['status'] = r.get(self.mf['status_locker'])
            row['tipo_locker'] = r.get(self.mf['tipo_locker'])
            row['area'] = r.get(self.f['area'])
            res.append(row)
        return res

    def format_perfil_pase(self, perfil_pase, id_user=None, empresa=None):
        certificaciones = []
        if not perfil_pase.get('nombre_permiso') :
            return {}
        for idx, name in enumerate(perfil_pase.get('nombre_permiso',[])):
            cert = {}
            cert['nombre_certificacion'] = name
            vigencia = perfil_pase.get('vigencia_certificado',[])
            if len(vigencia) >= (idx+1):
                cert.update({'vigencia':vigencia[idx]})
            tipo_vigencia = perfil_pase.get('vigencia_certificado_en',[])
            if len(tipo_vigencia) >= (idx+1):
                cert.update({'tipo_vigencia':tipo_vigencia[idx]})
            if id_user:
                z = self.get_valiaciones_certificado(name, id_user, empresa)
                cert['status'] = z
            certificaciones.append(cert)
        return certificaciones

    def format_vehiculos(self, data):
        res = []
        for v in data:
            row = {}
            row['color'] = v.get(self.mf['color_vehiculo'],'').title()
            row['placas'] = v.get(self.mf['placas_vehiculo'],'')
            row['tipo'] = v.get('tipo_vehiculo','')
            row['marca_vehiculo'] = v.get(self.mf['marca_vehiculo'],'')
            row['modelo_vehiculo'] = v.get(self.mf['modelo_vehiculo'],'')
            row['nombre_estado'] = v.get('state','')
            row['foto_vehiculo'] = v.get('foto_vehiculo','') or []
            res.append(row)
        return res

    def format_vehiculos_simple(self, data):
        res = []
        for v in data:
            row = {}
            row['color'] = v.get('color_vehiculo','') or v.get('color','') or  v.get(self.mf['color_vehiculo'],'')or ''
            row['placas'] = v.get('placas_vehiculo','') or v.get('placas','')  or v.get(self.mf['placas_vehiculo'],'')or  ''
            row['tipo'] = v.get('tipo_vehiculo','') or v.get('tipo','') or v.get(self.mf['tipo_vehiculo'],'') or ''
            row['marca'] = v.get('marca_vehiculo','') or v.get(self.mf['marca_vehiculo'],'') or ''
            row['modelo'] = v.get('modelo_vehiculo','') or v.get(self.mf['modelo_vehiculo'],'') or ''
            row['estado'] = v.get('nombre_estado','')or v.get('state','') or v.get(self.mf['nombre_estado'],'') or ''
            row['foto_vehiculo'] = v.get('foto_vehiculo','') or []
            res.append(row)
        return res

    def format_equipos_simple(self, data):
        res = []
        for r in data:
            row = {}
            row['modelo'] = r.get('modelo_articulo','')  or r.get(self.mf['marca_articulo'],'') or ''
            row['marca'] = r.get('marca_articulo','') or r.get(self.mf['marca_articulo'],'') or ''
            row['serie'] = r.get('numero_serie','') or r.get(self.mf['numero_serie'],'') or''
            row['nombre'] = r.get('nombre_articulo','') or r.get(self.mf['nombre_articulo'],'') or ''
            row['tipo'] = r.get('tipo_equipo_pase') or r.get('tipo_equipo','').title() or self._tipo_equipo_de_pase(r) or ''
            row['color'] = r.get('color_articulo','').title() or r.get(self.mf['color_articulo'],'') or ''
            row['foto_equipo'] = r.get('foto_equipo','') or []
            res.append(row)
        return res

    def format_vehiculos_last_move(self, data):
        res = []
        for v in data:
            row = {}
            row['color_vehiculo'] = v.get('color','').title()
            row['placas_vehiculo'] = v.get('placas','')
            row['tipo_vehiculo'] = v.get('tipo','')
            row['marca_vehiculo'] = v.get('marca_vehiculo','')
            row['modelo_vehiculo'] = v.get('modelo_vehiculo','')
            row['nombre_estado'] = v.get('nombre_estado','')
            res.append(row)
        return res

    def format_visita(self, data):
        res = []
        for r in data:
            row = {}
            row['user_id']=self.unlist(r.get('user_id',[])) or ""
            row['nombre']=self.unlist(r.get('note_guard',[])) or ""
            row['departamento']=self.unlist(r.get('worker_department',[])) or ""
            row['posicion']=self.unlist(r.get('worker_position',[])) or ""
            row['email']=self.unlist(r.get('email',[])) or ""
            res.append(row)
        return res

    def get_attendance_images(self, user_id):
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.REGISTRO_ASISTENCIA,
                **self.owner_match(user_id),
            }},
            {"$sort": {"created_at": -1}},
            {"$limit": 1},
            {"$project": {
                "_id": 0,
                "start_turn_image": {"$ifNull": [f"$answers.{self.f['image_checkin']}", ""]},
                "end_turn_image": {"$ifNull": [f"$answers.{self.f['foto_cierre_turno']}", ""]},
                "roles": f"$answers.{self.f['grupo_roles']}",
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = {}
        if data:
            format_data = self.unlist(data)
        return format_data

    def es_rol_administrativo(self, user_id=None):
        """
        True si el usuario tiene algun rol administrativo configurado.
        Mismo criterio que do_checkin: regex 'admin' sobre el nombre del rol.
        """
        if user_id is None:
            user_id = self.user.get('user_id')
        if not user_id:
            return False
        return any(
            re.search('admin', rol, re.IGNORECASE)
            for rol in self.get_roles_usuario(user_id) if rol
            )

    def _permiso_abierto(self):
        # permiso sin restriccion de areas para una ubicacion
        return {
            'areas': [],
            'areas_default': [],
            'sin_limite': True,
            'es_default': False,
            'escritura': True,
            }

    def get_areas_modulo(self, locations=None, uso=None,
                         con_permisos=False, user_id=None, username=None):
        """
        Areas de una o varias ubicaciones para un modulo.
        `uso` aplica la marca "Utilizar Area en:" del campo utilizar_area_en:
        si la ubicacion tiene alguna area marcada con ese uso, solo esas; si no
        tiene ninguna, todas. uso=None no filtra por marca.
        `con_permisos` limita a las areas asignadas al empleado en
        configuracion_areas_y_empleados y, sin `locations`, usa las ubicaciones
        del propio empleado; un rol administrativo se lo salta. Sin permisos
        `locations` es obligatorio: no hay de donde inferirlas.
        `ubicaciones_escritura` son las de `ubicaciones_user` donde el empleado
        puede crear registros (Permiso != solo_lectura); sin permisos, todas.
        Returns:
        {'ubicaciones_user': [...], 'ubicaciones_default': [...],
         'ubicaciones_escritura': [...],
         'ubicaciones_detalle': [{'ubicacion', 'es_default', 'escritura',
                                  'areas': [{'nombre_area', 'es_default'}]}],
         'areas_by_location': [nombre_area, ...]}
        """
        if locations and not isinstance(locations, list):
            locations = [locations]
        locations = [l for l in (locations or []) if l]

        res = {
            'ubicaciones_user': [],
            'ubicaciones_default': [],
            'ubicaciones_escritura': [],
            'ubicaciones_detalle': [],
            'areas_by_location': [],
            }

        if con_permisos:
            permisos = self.get_ubicaciones_permitidas(user_id=user_id, username=username)
            if self.es_rol_administrativo(user_id):
                # un rol administrativo no se limita a las areas de su configuracion
                for location in locations:
                    permisos.setdefault(location, self._permiso_abierto())
                for permiso in permisos.values():
                    permiso['sin_limite'] = True
            ubicaciones = [l for l in permisos if not locations or l in locations]
        else:
            permisos = {location: self._permiso_abierto() for location in locations}
            ubicaciones = list(locations)

        if not ubicaciones:
            return res

        areas_por_ubicacion = self.get_areas_por_uso(ubicaciones, uso=uso)

        areas_planas = set()
        for location in sorted(ubicaciones):
            permiso = permisos[location]
            areas_uso = areas_por_ubicacion.get(location, [])
            if permiso['sin_limite']:
                areas = list(areas_uso)
            else:
                areas = [a for a in areas_uso if a in permiso['areas']]

            res['ubicaciones_user'].append(location)
            if permiso['es_default']:
                res['ubicaciones_default'].append(location)
            escritura = permiso.get('escritura', True)
            if escritura:
                res['ubicaciones_escritura'].append(location)
            res['ubicaciones_detalle'].append({
                'ubicacion': location,
                'es_default': permiso['es_default'],
                'escritura': escritura,
                'areas': [
                    {'nombre_area': area, 'es_default': area in permiso['areas_default']}
                    for area in areas
                    ],
                })
            areas_planas.update(areas)

        res['areas_by_location'] = sorted(areas_planas)
        return res

    def get_areas_pase(self, locations=None, user_id=None, username=None):
        """
        Areas utilizables para pase de entrada: marca 'pases' + permisos del
        empleado. Sin `locations` regresa todas las ubicaciones del empleado.
        """
        return self.get_areas_modulo(locations, uso='pases', con_permisos=True,
                                     user_id=user_id, username=username)

    def get_areas_by_locations(self, location_names):
        # delega en get_areas_pase; se conserva la llave de respuesta por
        # compatibilidad con clave10 y soter
        return {
            "areas_by_location": self.get_areas_pase(location_names).get('areas_by_location', [])
        }

    def get_area_images(self, areas, location=None):
        if not location:
            location = self.answers.get(self.CONFIGURACION_RECORRIDOS_OBJ_ID, {}).get(self.Location.f['location'], '')
        format_areas = []
        for area in areas:
            if isinstance(area, dict):
                area = area.get(self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID, {}).get(self.Location.f['area'], '')
            if area:
                format_areas.append(area)
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.AREAS_DE_LAS_UBICACIONES,
                f"answers.{self.Location.UBICACIONES_CAT_OBJ_ID}.{self.Location.f['location']}": location,
                f"answers.{self.Location.f['area']}": {"$in": format_areas}
            }},
            {"$project": {
                "_id": 0,
                "tag_id": f"$answers.{self.f['area_tag_id']}",
                "ubicacion": f"$answers.{self.Location.UBICACIONES_CAT_OBJ_ID}.{self.Location.f['location']}",
                "area": f"$answers.{self.Location.f['area']}",
                "tipo_de_area": f"$answers.{self.Location.TIPO_AREA_OBJ_ID}.{self.f['tipo_de_area']}",
                "foto_del_area": f"$answers.{self.f['area_foto']}",
            }}
        ]
        res = self.cr.aggregate(query)
        format_res = list(res)
        return format_res

    def get_access_notes(self, location_name, area_name):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.ACCESOS_NOTAS,
            f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}":location_name,
            f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['area']}":area_name
            }
        query = [
            {'$match': match_query },
            {'$project': self.project_format(self.notes_project_fields)},
            {'$sort':{self.f['note_open_date']:1}}
            ]
        return self.format_cr_result(self.cr.aggregate(query))

    def get_anfitrion_data(self, anfitrion_id):
        query = [
            {"$match": {
                "form_id": self.USUARIOS_FORM,
                "deleted_at": {"$exists": False},
                f"answers.{self.mf['id_usuario']}": anfitrion_id
            }},
            {"$sort": {"created_at": -1}},
            {"$limit": 1},
            {"$project": {
                "_id": 0,
                "answers": 1
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = []
        if data:
            format_data = self.unlist(data)
        return format_data

    def get_booths_guards(self, location=None, area=None, solo_disponibles=False, **kwargs):
        res = {}
        if not area:
            default_booth , user_booths = self.get_user_booth(search_default=False)
            if not default_booth:
                return False
            location = default_booth.get('location')
            area = default_booth.get('area')
        guards_positions = self.config_get_guards_positions()
        if not guards_positions:
            self.LKFException({"status_code":400, "msg":'No Existen puestos de guardias configurados.'})
        for guard_type in guards_positions:
            puesto = guard_type['tipo_de_guardia']
            if kwargs.get('position') and kwargs['position'] != puesto:
                continue
            res[puesto] = res.get(puesto,
                self.get_users_by_location_area(location, area, **{'position': guard_type['puestos']})
                )
        uids = []
        for pos, user in res.items():
            uids += [x['user_id'] for x in user]

        pics = self.get_employee_pic(uids)
        for pos, user in res.items():
            for x in user:
                if x['user_id'] in list(pics.keys()):
                    x['picture'] = pics[x['user_id']]
        if solo_disponibles:
            uids = []
            disponibles = []
            for pos, user in res.items():
                for x in user:
                    if x['user_id'] not in uids:
                        uids.append(x['user_id'])
            active_employees = self.get_employee_checkin_status(uids)
            uids = []
            for uid, user_st in active_employees.items():
                uids.append(uid)
                user_status = user_st.get('status')
                if user_st.get('status') == 'out':
                    disponibles.append(uid)
            res_disp = {}
            for pos, user in res.items():
                for x in user:
                    if x['user_id'] in disponibles:
                        res_disp[pos] = res_disp.get(pos,[])
                        res_disp[pos].append(x)
                    elif x['user_id'] not in uids:
                        res_disp[pos] = res_disp.get(pos,[])
                        res_disp[pos].append(x)
            res = res_disp
        return res

    def get_booth_status(self, booth_area, location):
        last_chekin = self.get_last_checkin(location, booth_area)
        booth_status = {
            "status":'Cerrada',
            "guard_on_dutty":'',
            "user_id":'',
            "stated_at":'',
            "fotografia_inicio_turno":[],
            "fotografia_cierre_turno":[],
            }
        if last_chekin.get('checkin_type') in ['entrada','apertura','disponible', 'abierta']:
            #todo
            #user_id
            booth_status['status'] = 'Abierta'
            booth_status['guard_on_dutty'] = last_chekin.get('employee')
            booth_status['stated_at'] = last_chekin.get('boot_checkin_date')
            booth_status['checkin_id'] = last_chekin.get('_id', last_chekin.get('id', ''))
            booth_status['fotografia_inicio_turno'] = last_chekin.get('fotografia_inicio_turno',[])
            booth_status['fotografia_cierre_turno'] = last_chekin.get('fotografia_cierre_turno',[])
        return booth_status

    def get_open_checkin(self, location, area):
        """Busca explícitamente un registro de checkin con estado abierto para una caseta.
        A diferencia de get_last_checkin, filtra por checkin_type abierto antes de ordenar,
        evitando falsos negativos cuando el registro más reciente ya fue cerrado."""
        open_statuses = ['entrada', 'apertura', 'disponible', 'abierta']
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CHECKIN_CASETAS,
                f"answers.{self.checkin_fields['cat_location']}": location,
                f"answers.{self.checkin_fields['cat_area']}": area,
                f"answers.{self.checkin_fields['checkin_type']}": {"$in": open_statuses},
            }},
            {'$project': self.project_format(self.checkin_fields)},
            {'$sort': {'created_at': -1}},
            {'$limit': 1},
        ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def get_booth_config(self, location):
        """
        Se obtiene la configuracion de la ubicacion de la forma Configuracion Modulo Seguridad
        Opciones actuales: impresion_de_pase, auto_acceso
        Args:
            location  (str): Ubicacion de la caseta.
        Returns:
            Lista de configuraciones
        """
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CONF_MODULO_SEGURIDAD,
            }},
            {'$sort': {'updated_at': -1}},
            {'$limit': 1},
            {'$project': {
                "answers": 1,
            }},
            {'$unwind': f"$answers.{self.conf_modulo_seguridad['grupo_requisitos']}"},
            {'$match': {
                f"answers.{self.conf_modulo_seguridad['grupo_requisitos']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": location
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = []
        if data:
            data = self.unlist(data)
            configuracion_de_accesos = data.get('configuracion_de_accesos', [])
            format_data = list(set(configuracion_de_accesos))
        return format_data

    def get_booth_stats(self, booth_area, location):
        res ={
                "in_invitees":11,
                "articulos_concesionados":12,
                "incidentes_pendites": 13,
                "vehiculos_estacionados": 14,
                "gefetes_pendientes": 15,
            }
        return res

    def _size_vehiculos_con_tipo(self, vehiculos):
        """
        Cuenta los vehiculos del grupo que tienen tipo. Los vehiculos sin tipo son
        renglones vacios del grupo y get_list_bitacora (desglose='vehiculos') los
        excluye; el contador de vehiculos dentro debe usar la misma regla (TB-099).
        """
        tipo = f"$$v.{self.TIPO_DE_VEHICULO_OBJ_ID}.{self.mf['tipo_vehiculo']}"
        return {'$size': {'$filter': {
            'input': vehiculos,
            'as': 'v',
            'cond': {'$not': [{'$in': [{'$ifNull': [tipo, None]}, ["", None]]}]},
        }}}

    def get_page_stats(self, booth_area, location, page='', month=None, year=None, dateFrom='', dateTo='', filterDate='', dynamic_filters=None):
        timezone = pytz.timezone(self.user.get('timezone', 'America/Mexico_City'))
        today = datetime.now(timezone).strftime("%Y-%m-%d")
        res={}
        dynamic_filters = dynamic_filters or []
        if page == 'Turnos':
            #Visitas dentro, Gafetes pendientes y Vehiculos estacionados
            query_visitas = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_ACCESOS,
                    f"answers.{self.bitacora_fields['status_visita']}": "entrada",
                    f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.pase_entrada_fields['status_pase']}": {"$in": ["Activo"]},
                    f"answers.{self.bitacora_fields['caseta_entrada']}": booth_area,
                    f"answers.{self.bitacora_fields['ubicacion']}": location,
                    # f"answers.{self.mf['fecha_entrada']}": {"$gte": f"{today} 00:00:00", "$lte": f"{today} 23:59:59"}
                }},
                {'$project': {
                    '_id': 1,
                    'vehiculos': {"$ifNull": [f"$answers.{self.mf['grupo_vehiculos']}", []]},
                    'equipos': {"$ifNull": [f"$answers.{self.mf['grupo_equipos']}", []]},
                    'status_visita': f"$answers.{self.bitacora_fields['status_visita']}",
                    'id_gafete': f"$answers.{self.GAFETES_CAT_OBJ_ID}.{self.gafetes_fields['gafete_id']}",
                    'status_gafete': f"$answers.{self.mf['status_gafete']}"
                }},
                {'$group': {
                    '_id': None,
                    'total_visitas_dentro': {'$sum': 1},
                    'total_equipos_dentro': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_visita', 'entrada']},
                                'then': {'$size': '$equipos'},
                                'else': 0
                            }
                        }
                    },
                    'total_vehiculos_dentro': {'$sum': self._size_vehiculos_con_tipo('$vehiculos')},
                    'gafetes_info': {
                        '$push': {
                            'id_gafete':'$id_gafete',
                            'status_gafete':'$status_gafete'
                        }
                    }
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_visitas))
            total_vehiculos_dentro = resultado[0]['total_vehiculos_dentro'] if resultado else 0
            total_visitas_dentro = resultado[0]['total_visitas_dentro'] if resultado else 0
            total_equipos_dentro = resultado[0]['total_equipos_dentro'] if resultado else 0
            gafetes_info = resultado[0]['gafetes_info'] if resultado else []
            gafetes_pendientes = sum(1
                for gafete in gafetes_info
                    if gafete.get('id_gafete') and gafete.get('status_gafete', '').lower() != 'entregado'
            )

            res['total_vehiculos_dentro'] = total_vehiculos_dentro
            res['in_invitees'] = total_visitas_dentro
            res['total_equipos_dentro'] = total_equipos_dentro
            res['gafetes_pendientes'] = gafetes_pendientes

            #Articulos concesionados
            query_concesionados = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.CONCESSIONED_ARTICULOS,
                    f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": location,
                }},
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'articulos_concesionados': {'$sum': 1}
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_concesionados))
            articulos_concesionados = resultado[0]['articulos_concesionados'] if resultado else 0

            res['articulos_concesionados'] = articulos_concesionados

            #Incidentes pendientes
            query_incidentes = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_INCIDENCIAS,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.incidence_fields['area_incidencia']}": booth_area,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.incidence_fields['ubicacion_incidencia']}": location,
                    f"answers.{self.incidence_fields['estatus']}": 'abierto'
                }},
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'incidentes_pendientes': {'$sum': 1}
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_incidentes))
            incidentes_pendientes = resultado[0]['incidentes_pendientes'] if resultado else 0

            res['incidentes_pendites'] = incidentes_pendientes

            #Fallas pendientes
            query_fallas = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_FALLAS,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_caseta']}": booth_area,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_ubicacion']}": location,
                    f"answers.{self.fallas_fields['falla_estatus']}": 'abierto',
                    # f"answers.{self.incidence_fields['fecha_hora_incidencia']}": {"$gte": today,"$lt": f"{today}T23:59:59"}
                }},
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'fallas_pendientes': {'$sum': 1}
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_fallas))
            fallas_pendientes = resultado[0]['fallas_pendientes'] if resultado else 0

            res['fallas_pendientes'] = fallas_pendientes

        elif page == 'Accesos' or page == 'Bitacoras':
            #Visitas en el dia, personal dentro, vehiculos dentro, salidas registradas y personas dentro
            zona = self.user.get('timezone', 'America/Monterrey')
            if filterDate and filterDate != "range":
                dateFrom, dateTo = self.get_range_dates(filterDate, zona)
                if dateFrom:
                    dateFrom = str(dateFrom)
                if dateTo:
                    dateTo = str(dateTo)

            extra_match = {}
            for item in dynamic_filters:
                if item.get('key') == 'perfil_visita':
                    extra_match[f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_perfil']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'visita_a':
                    extra_match[f"answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}"] = {"$in": item.get('value')}

            if dateFrom and dateTo:
                date_floor, date_ceiling = dateFrom, dateTo
                salida_floor, salida_ceiling = dateFrom, dateTo
            else:
                date_floor, date_ceiling = f"{today} 00:00:00", f"{today} 23:59:59"
                salida_floor, salida_ceiling = f"{today} 00:00:00", None

            # Bitácoras manda una lista de ubicaciones (selector del header); Accesos manda la de
            # la caseta, que si es multiubicación incluye también sus ubicaciones extra.
            stats_locations = location if isinstance(location, list) else [location]
            stats_locations = [loc for loc in stats_locations if loc]
            if page == 'Accesos' and len(stats_locations) == 1 and booth_area and booth_area != 'todas':
                stats_locations = self.get_booth_locations(booth_area, stats_locations[0])

            match_query_one = {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_ACCESOS,
                f"answers.{self.bitacora_fields['ubicacion']}": {"$in": stats_locations},
            }
            if dateFrom and dateTo:
                match_query_one[f"answers.{self.mf['fecha_entrada']}"] = {"$gte": dateFrom, "$lte": dateTo}
            else:
                match_query_one[f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.pase_entrada_fields['status_pase']}"] = {"$in": ["Activo"]}
            match_query_one.update(extra_match)

            match_query_two = {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_ACCESOS,
                f"answers.{self.bitacora_fields['ubicacion']}": {"$in": stats_locations},
                f"answers.{self.mf['fecha_entrada']}": {"$gte": date_floor, "$lte": date_ceiling}
            }
            if not (dateFrom and dateTo):
                match_query_two[f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.pase_entrada_fields['status_pase']}"] = {"$in": ["Activo"]}
            match_query_two.update(extra_match)

            if not booth_area == 'todas' and booth_area:
                match_query_one.update({
                    f"answers.{self.bitacora_fields['caseta_entrada']}": booth_area,
                })
                match_query_two.update({
                    f"answers.{self.bitacora_fields['caseta_entrada']}": booth_area,
                })

            query_visitas = [
                {'$match': match_query_one},
                {'$project': {
                    '_id': 1,
                    'vehiculos': {"$ifNull": [f"$answers.{self.mf['grupo_vehiculos']}", []]},
                    'equipos': {"$ifNull": [f"$answers.{self.mf['grupo_equipos']}", []]},
                    'perfil': f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_perfil']}",
                    'status_visita': f"$answers.{self.bitacora_fields['status_visita']}",
                    'fecha_salida': f"$answers.{self.mf['fecha_salida']}"
                }},
                {'$group': {
                    '_id': None,
                    'visitas_en_dia': {'$sum': 1},
                    'total_vehiculos_dentro': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_visita', 'entrada']},
                                'then': self._size_vehiculos_con_tipo('$vehiculos'),
                                'else': 0
                            }
                        }
                    },
                    'total_equipos_dentro': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_visita', 'entrada']},
                                'then': {'$size': '$equipos'},
                                'else': 0
                            }
                        }
                    },
                    'detalle_visitas': {
                        '$push': {
                            'perfil': '$perfil',
                            'status_visita': '$status_visita',
                            'fecha_salida': '$fecha_salida'
                        }
                    }
                }}
            ]

            query_visitas_dia = [
                {'$match': match_query_two},
                {'$project': {
                    '_id': 1,
                    'vehiculos': {"$ifNull": [f"$answers.{self.mf['grupo_vehiculos']}", []]},
                    'equipos': {"$ifNull": [f"$answers.{self.mf['grupo_equipos']}", []]},
                    'perfil': f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_perfil']}",
                    'status_visita': f"$answers.{self.bitacora_fields['status_visita']}"
                }},
                {'$group': {
                    '_id': None,
                    'visitas_en_dia': {'$sum': 1},
                    'total_vehiculos_dentro': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_visita', 'entrada']},
                                'then': self._size_vehiculos_con_tipo('$vehiculos'),
                                'else': 0
                            }
                        }
                    },
                    'total_equipos_dentro': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_visita', 'entrada']},
                                'then': {'$size': '$equipos'},
                                'else': 0
                            }
                        }
                    },
                    'detalle_visitas': {
                        '$push': {
                            'perfil': '$perfil',
                            'status_visita': '$status_visita'
                        }
                    }
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_visitas))
            resultado_dia = self.format_cr(self.cr.aggregate(query_visitas_dia))

            total_vehiculos_dentro = resultado[0]['total_vehiculos_dentro'] if resultado else 0
            total_equipos_dentro = resultado[0]['total_equipos_dentro'] if resultado else 0
            detalle_visitas_todas = resultado[0]['detalle_visitas'] if resultado else []
            visitas_en_dia = resultado_dia[0]['visitas_en_dia'] if resultado_dia else 0

            personal_dentro = 0
            salidas = 0
            personas_dentro = 0

            for visita in detalle_visitas_todas:
                status_visita = visita['status_visita'].lower()

                if dateFrom and dateTo:
                    if status_visita == "entrada":
                        personas_dentro += 1
                    elif status_visita == "salida":
                        salidas += 1
                else:
                    if status_visita == "entrada":
                        personas_dentro += 1

                    fecha_salida = visita.get('fecha_salida')
                    if fecha_salida and fecha_salida >= salida_floor and (not salida_ceiling or fecha_salida <= salida_ceiling):
                        salidas += 1

            res['total_vehiculos_dentro'] = total_vehiculos_dentro
            res['total_equipos_dentro'] = total_equipos_dentro
            res['visitas_en_dia'] = visitas_en_dia
            res['personal_dentro'] = personal_dentro
            res['salidas_registradas'] = salidas
            res['personas_dentro'] = personas_dentro

            query_paqueteria = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.PAQUETERIA,
                    f"answers.{self.paquetes_fields['estatus_paqueteria']}": "guardado",
                    f"answers.{self.paquetes_fields['fecha_recibido_paqueteria']}": {"$gte": f"{today} 00:00:00", "$lte": f"{today} 23:59:59"}
                }},
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'paquetes_recibidos': {'$sum': 1},
                }}
            ]

            resultado_paquetes = self.format_cr(self.cr.aggregate(query_paqueteria))
            paquetes_recibidos = resultado_paquetes[0]['paquetes_recibidos'] if resultado_paquetes else 0

            res['paquetes_recibidos'] = paquetes_recibidos

        elif page == 'Incidencias':
            #Incidentes por dia, por semana y por mes
            now = datetime.now(pytz.timezone("America/Mexico_City"))
            today_date = now.date()
            user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
            zona = user_data.get('timezone','America/Monterrey')
            dateFromWeek, dateToWeek = self.get_range_dates('this_week', zona)

            match_query_incidentes = {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_INCIDENCIAS,
            }

            if location:
                match_query_incidentes.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.incidence_fields['ubicacion_incidencia']}": location,
                })
            if booth_area:
                match_query_incidentes.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.incidence_fields['area_incidencia']}": booth_area,
                })

            query_incidentes = [
                {'$match': match_query_incidentes},
                {'$addFields': {
                    'fecha_incidencia': {
                        '$dateFromString': {
                            'dateString': f"$answers.{self.incidence_fields['fecha_hora_incidencia']}",
                            'format': "%Y-%m-%d %H:%M:%S"
                        }
                    }
                }},
                {'$facet': {
                    'por_dia': [
                        {'$match': {
                            'fecha_incidencia': {
                                '$gte': datetime.combine(today_date, time.min),
                                '$lte': datetime.combine(today_date, time.max)
                            }
                        }},
                        {'$count': 'incidentes_x_dia'}
                    ],
                    'por_semana': [
                        {'$match': {
                            'fecha_incidencia': {
                                '$gte': dateFromWeek,
                                '$lte': dateToWeek
                            }
                        }},
                        {'$group': {
                            '_id': {
                                'year': {'$isoWeekYear': '$fecha_incidencia'},
                                'week': {'$isoWeek': '$fecha_incidencia'}
                            },
                            'incidentes_x_semana': {'$sum': 1}
                        }}
                    ],
                    'por_mes': [
                        {'$match': {
                            'fecha_incidencia': {
                                '$gte': datetime.combine(today_date.replace(day=1), time.min),
                                '$lte': datetime.combine(today_date, time.max)
                            }
                        }},
                        {'$group': {
                            '_id': {
                                'year': {'$year': '$fecha_incidencia'},
                                'month': {'$month': '$fecha_incidencia'}
                            },
                            'incidentes_x_mes': {'$sum': 1}
                        }}
                    ]
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_incidentes))[0]

            res['incidentes_x_dia'] = resultado['por_dia'][0]['incidentes_x_dia'] if resultado['por_dia'] else 0
            res['incidentes_x_semana'] = resultado['por_semana'][0]['incidentes_x_semana'] if resultado['por_semana'] else 0
            res['incidentes_x_mes'] = resultado['por_mes'][0]['incidentes_x_mes'] if resultado['por_mes'] else 0

            match_query_fallas = {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_FALLAS,
                f"answers.{self.fallas_fields['falla_estatus']}": 'abierto',
            }

            if location:
                match_query_fallas.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_ubicacion']}": location,
                })
            if booth_area:
                match_query_fallas.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_caseta']}": booth_area,
                })

            #Fallas pendientes
            query_fallas = [
                {'$match': match_query_fallas},
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'fallas_pendientes': {'$sum': 1}
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_fallas))
            fallas_pendientes = resultado[0]['fallas_pendientes'] if resultado else 0

            res['fallas_pendientes'] = fallas_pendientes

        elif page == 'Articulos':
            #Articulos concesionados pendientes
            match_query_concesionados = {
                "deleted_at": {"$exists": False},
                "form_id": self.CONCESSIONED_ARTICULOS,
                f"answers.{self.cons_f['status_concesion']}": {"$in": ['abierto', 'parcial', 'devuelto']},
            }

            if location:
                match_query_concesionados.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": location,
                })

            query_concesionados = [
                {'$match': match_query_concesionados},
                {'$project': {
                    '_id': f"$answers.{self.cons_f['status_concesion']}",
                }},
                {'$group': {
                    '_id': '$_id',
                    'total': {'$sum': 1}
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_concesionados))
            format_resultado = {
                'abierto': 0,
                'parcial': 0,
                'devuelto': 0
            }
            if resultado:
                format_resultado = {item['_id']: item['total'] for item in resultado}

            res['articulos_concesionados_abierto'] = format_resultado.get('abierto', 0)
            res['articulos_concesionados_parcial'] = format_resultado.get('parcial', 0)
            res['articulos_concesionados_devuelto'] = format_resultado.get('devuelto', 0)

            #Articulos perdidos
            query_perdidos = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_OBJETOS_PERDIDOS,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}.{self.perdidos_fields['ubicacion_perdido']}": location,
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}.{self.perdidos_fields['area_perdido']}": booth_area,
                }},
                {'$project': {
                    '_id': 1,
                    'status_perdido': f"$answers.{self.perdidos_fields['estatus_perdido']}",
                }},
                {'$group': {
                    '_id': None,
                    'perdidos_info': {
                        '$push': {
                            'status_perdido':'$status_perdido'
                        }
                    }
                }}
            ]

            resultado = self.format_cr(self.cr.aggregate(query_perdidos))
            perdidos_info = resultado[0]['perdidos_info'] if resultado else []

            articulos_perdidos = 0
            for perdido in perdidos_info:
                status_perdido = perdido.get('status_perdido', '').lower()
                if status_perdido not in ['entregado', 'donado']:
                    articulos_perdidos += 1

            res['articulos_perdidos'] = articulos_perdidos

            match_query_paqueteria = {
                "deleted_at": {"$exists": False},
                "form_id": self.PAQUETERIA,
                f"answers.{self.paquetes_fields['estatus_paqueteria']}": "guardado",
            }

            if location:
                match_query_paqueteria.update({
                    f"answers.{self.paquetes_fields['ubicacion_paqueteria']}": location,
                })
            if booth_area and not booth_area == "todas" and not booth_area == "":
                match_query_paqueteria.update({
                    f"answers.{self.paquetes_fields['area_paqueteria']}": booth_area,
                })

            query_paqueteria = [
                {'$match': match_query_paqueteria },
                {'$project': {
                    '_id': 1,
                }},
                {'$group': {
                    '_id': None,
                    'paquetes_recibidos': {'$sum': 1},
                }}
            ]

            resultado_paquetes = self.format_cr(self.cr.aggregate(query_paqueteria))
            paquetes_recibidos = resultado_paquetes[0]['paquetes_recibidos'] if resultado_paquetes else 0

            res['paquetes_recibidos'] = paquetes_recibidos

        elif page == 'Notas':
            #Notas
            match_query = {
                "deleted_at": {"$exists": False},
                "form_id": self.ACCESOS_NOTAS,
                f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": location,
            }

            if booth_area and not booth_area == "todas" and not booth_area == "":
                match_query.update({
                    f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area']}": booth_area,
                })

            query_notas = [
                {'$match': match_query},
                {'$project': {
                    '_id': 1,
                    'nota_status': f"$answers.{self.notes_fields['note_status']}",
                    'fecha_apertura': f"$answers.{self.notes_fields['note_open_date']}",
                    'fecha_cierre': f"$answers.{self.notes_fields['note_close_date']}"
                }},
            ]

            notas = self.format_cr(self.cr.aggregate(query_notas))
            notas_del_dia = 0
            notas_abiertas = 0
            notas_cerradas = 0

            for nota in notas:
                if(nota.get('nota_status') == 'abierto'):
                    notas_abiertas += 1
                if(nota.get('fecha_apertura') >= f"{today} 00:00:00" and nota.get('fecha_apertura') <= f"{today} 23:59:59"):
                    notas_del_dia += 1
                if(nota.get('fecha_cierre') and nota.get('nota_status') == 'cerrado'):
                    notas_cerradas += 1

            res['notas_abiertas'] = notas_abiertas
            res['notas_del_dia'] = notas_del_dia
            res['notas_cerradas'] = notas_cerradas

        elif page == 'PasesHistorial':
            employee = self.get_employee_data(user_id=self.user.get('user_id'), get_one=True)
            query_pases = [
                {"$match": {
                    "deleted_at": {"$exists": False},
                    "form_id": self.PASE_ENTRADA,
                    '$or': [
                    {
                        f"answers.{self.pase_entrada_fields['visita_a']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}": employee.get('worker_name')
                    },
                    {
                        'created_by_id': self.user.get('user_id')
                    }
                        ]
                    }
                },
                {
                    "$group": {
                        "_id": f"$answers.{self.pase_entrada_fields['status_pase']}",
                        "total": {"$sum": 1}
                    }
                }
            ]
            pases = self.format_cr(self.cr.aggregate(query_pases))
            if pases:
                for item in pases:
                    if item.get('_id') == 'activo':
                        res['pases_activos'] = item.get('total')
                    if item.get('_id') == 'proceso':
                        res['pases_proceso'] = item.get('total')

        elif page == 'Asistencias':
            year_str = str(year).zfill(4)
            month_str = str(month).zfill(2)
            query_asistencias = [
                {'$match': {
                    "deleted_at": {"$exists": False},
                    "form_id": self.REGISTRO_ASISTENCIA,
                    f"answers.{self.f['status_turn']}": {"$exists": True},
                    f"answers.{self.f['fecha_inicio_turno']}": {
                        "$gte": f"{year_str}-{month_str}-01 00:00:00",
                        "$lte": f"{year_str}-{month_str}-31 23:59:59"
                    }
                }},
                {'$project': {
                    '_id': 1,
                    'status_turn': f"$answers.{self.f['status_turn']}",
                }},
                {'$group': {
                    '_id': None,
                    'total_asistencias': {
                        '$sum': {
                            '$cond': {
                                'if': {'$eq': ['$status_turn', 'presente']},
                                'then': 1,
                                'else': 0
                            }
                        }
                    },
                    'total_retardos': {
                        '$sum': {
                            '$cond': {
                                'if': {'$in': ['$status_turn', ['retardo', 'falta_por_retardo']]},
                                'then': 1,
                                'else': 0
                            }
                        }
                    },
                }}
            ]
            data = self.format_cr(self.cr.aggregate(query_asistencias))
            if data:
                data = self.unlist(data)
                res['total_asistencias'] = data.get('total_asistencias', 0)
                res['total_retardos'] = data.get('total_retardos', 0)
        return res

    def get_certificacion(self, certificacion, id_user, empresa=None):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CARGA_PERMISOS_VISITANTES,
            f"answers.{self.DEFINICION_REQUERIMIENTOS_OBJ_ID}.{self.mf['nombre_permiso']}":certificacion,
            f"answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['curp']}":id_user,
        }
        if empresa:
            match_query.update(
                {f"answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}":empresa}
            )
        result  =self.format_cr(self.cr.find(match_query,{'answers':1}), get_one=True)
        result  = self._labels(result, self.mf)
        return result



    def get_config_modulo_seguridad(self, ubicaciones=[], tipo_de_pase="", account_id=''):
        #TODO Verificar por que se envia asi la lista
        if isinstance(ubicaciones, list) and ubicaciones and isinstance(ubicaciones[0], dict):
            ubicaciones = [u.get('name') or u.get('id') for u in ubicaciones]
        requerimientos = set()
        envios = set()
        condiciones_servicio = {}
        auto_activacion = False
        acompanantes_requeridos = False
        config, grupos = self.get_grupos_requisitos_ubicaciones(ubicaciones)
        #---Logo general de la forma; se reemplaza por el de la ubicación si trae
        logotipo_pase = self.unlist(config.get('logotipo_pase', [])) or ""
        logo_ubicacion = ""
        for grupo in grupos:
            #---Condiciones de servicio (solo del grupo que coincide con la ubicación)
            condiciones_servicio["opcion_condiciones_servicio"] = grupo.get('opcion_condiciones_servicio', '')
            condiciones_servicio["desc_condiciones_servicio"] = grupo.get('desc_condiciones_servicio', '')
            condiciones_servicio["doc_condiciones_servicio"] = grupo.get('doc_condiciones_servicio', '')
            condiciones_servicio["url_condiciones_servicio"] = grupo.get('url_condiciones_servicio', '')

            #---Logo por ubicación: gana el del primer grupo que traiga imagen
            if not logo_ubicacion:
                logo_ubicacion = self.unlist(grupo.get('logo_por_ubicacion', [])) or ""

            #---Auto activación: basta con que una de las ubicaciones la tenga en "sí"
            if str(self.unlist(grupo.get('auto_activacion', '')) or '').strip().lower() in ('sí', 'si'):
                auto_activacion = True

            #---Acompañantes requeridos: igual, basta con una ubicación en "sí"
            if str(self.unlist(grupo.get('acompanantes_requeridos', '')) or '').strip().lower() in ('sí', 'si'):
                acompanantes_requeridos = True

            requerimientos.update(self.get_datos_requeridos_grupo(grupo))
            envios = set()
            envio_por_list = self.conf_modulo_seguridad.get('envio_por', [])
            for item in envio_por_list if isinstance(envio_por_list, list) else [envio_por_list]:
                envs = grupo.get(item) or grupo.get('envio_por', [])
                if envs:
                    if isinstance(envs, list):
                        envios.update(envs)
                    else:
                        envios.add(envs)

        if logo_ubicacion:
            logotipo_pase = logo_ubicacion

        tipos = self.get_tipos_de_pase(ubicaciones)
        permisos_certificaciones = self.get_permisos_por_perfil(tipo_de_pase) if tipo_de_pase else ""

        ubicaciones_list = ubicaciones if isinstance(ubicaciones, list) else [ubicaciones]
        ubicaciones_info = []
        for location_name in ubicaciones_list:
            if not location_name:
                continue
            location_address = self.get_location_address(location_name)
            ubicaciones_info.append({
                "name": location_name,
                "city": location_address.get('city'),
                "state": location_address.get('state'),
                "address": location_address.get('address'),
            })

        company = ""
        empresa_email = ""
        empresa_telefono = ""
        if account_id:
            employee = self.Employee.get_employee_data(user_id=account_id, get_one=True)
            company = employee.get("company", "")
            empresa_email = self.unlist(employee.get("usuario_email", "")) or ""
            empresa_telefono = self.unlist(employee.get("usuario_telefono", "")) or ""

        return {
            "ubicaciones": ubicaciones,
            "ubicaciones_info": ubicaciones_info,
            "requerimientos": list(requerimientos),
            "envios": list(envios),
            "tipos": tipos,
            "condiciones_servicio": condiciones_servicio,
            "permisos_certificaciones": permisos_certificaciones,
            "logotipo_pase": logotipo_pase,
            # "sí"/"no": si pase-entrada muestra el toggle "Activar pase por defecto".
            "auto_activacion": "sí" if auto_activacion else "no",
            "acompanantes_requeridos": "sí" if acompanantes_requeridos else "no",
            "empresa": {
                "nombre": company,
                "email": empresa_email,
                "telefono": empresa_telefono,
            },
        }


    def get_ubicaciones_from_answers(self, answers):
        """
        Regresa la lista de nombres de ubicaciones de un pase

        args:
            answers (json): Objeto de answers del pase

        return:
            ubicaciones (list): Lista de nombres de ubicacion
        """
        ubicaciones = []
        for ubicacion in answers.get(self.pase_entrada_fields['ubicaciones'], []) or []:
            if not isinstance(ubicacion, dict):
                continue
            nombre = ubicacion.get(self.pase_entrada_fields['ubicacion_cat'], {}).get(self.mf['ubicacion'], '')
            if nombre and nombre not in ubicaciones:
                ubicaciones.append(nombre)
        if not ubicaciones:
            ubicacion_cat = answers.get(self.UBICACIONES_CAT_OBJ_ID, {})
            if isinstance(ubicacion_cat, dict):
                nombre = ubicacion_cat.get(self.mf['ubicacion'], '')
                if nombre:
                    ubicaciones.append(nombre)
        return ubicaciones

    def get_docs_pase_link(self, requerimientos=[], docs_front=[]):
        """
        Arma el valor del parametro docs del link para completar el pase.
        Se suman los requerimientos de todas las ubicaciones del pase (el pase
        debe cumplir con el minimo de cada una) mas lo que mande el front.

        args:
            requerimientos (list): Datos requeridos (fotografia, identificacion)
            docs_front (list): Docs que manda el front (agregarFoto, agregarIdentificacion)

        return:
            docs (str): Ej. 'iden-foto'
        """
        docs_map = {
            'identificacion': 'iden',
            'agregaridentificacion': 'iden',
            'fotografia': 'foto',
            'agregarfoto': 'foto',
        }
        docs = []
        for item in list(requerimientos or []) + list(docs_front or []):
            if not isinstance(item, str):
                continue
            doc = docs_map.get(item.lower())
            if doc and doc not in docs:
                docs.append(doc)
        return '-'.join(docs)

    def get_datos_requeridos_grupo(self, grupo):
        """
        Regresa los datos requeridos (fotografia, identificacion) de un grupo de
        requisitos de la configuracion del modulo de seguridad.

        args:
            grupo (json): Grupo de requisitos

        return:
            datos_requeridos (list): Lista de datos requeridos
        """
        clave_conf = self.conf_modulo_seguridad.get('datos_requeridos')
        reqs = grupo.get('datos_requeridos') or grupo.get(clave_conf, []) or []
        if isinstance(reqs, str):
            reqs = [reqs,]
        return reqs if isinstance(reqs, list) else []

    def get_grupos_requisitos_ubicaciones(self, ubicaciones=[]):
        """
        Lee la configuracion del modulo de seguridad y regresa los grupos de
        requisitos que aplican a las ubicaciones dadas.

        args:
            ubicaciones (str|list): Nombre(s) de la ubicacion

        return:
            config (json): Configuracion del modulo de seguridad
            grupos (list): Grupos de requisitos que coinciden con las ubicaciones
        """
        #TODO Verificar por que se envia asi la lista
        if isinstance(ubicaciones, str):
            ubicaciones = [ubicaciones,]
        ubicaciones = [
            (u.get('name') or u.get('id')) if isinstance(u, dict) else u
            for u in ubicaciones or []
        ]
        ubicaciones = [u for u in ubicaciones if u]
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CONF_MODULO_SEGURIDAD,
            }},
            {'$sort': {'updated_at': -1}},
            {'$limit': 1},
            {'$project': {
                "grupo_requisitos": f"$answers.{self.conf_modulo_seguridad['grupo_requisitos']}",
                "logotipo_pase": f"$answers.{self.mf['logotipo_pase']}",
            }},
        ]
        raw_result = self.format_cr(self.cr.aggregate(query))
        config = raw_result[0] if raw_result else {}
        grupos = []
        for grupo in config.get('grupo_requisitos', []) or []:
            ubicacion = grupo.get('ubicacion', '')
            if ubicacion in ubicaciones:
                grupos.append(grupo)
        return config, grupos

    def get_requerimientos_pase(self, answers, access_pass=None):
        """
        Regresa los datos requeridos que aplican a un pase segun sus ubicaciones.

        args:
            answers (json): Objeto de answers del pase
            access_pass (json): Payload crudo del pase (opcional). Si trae
                explicitamente 'habilitar_fotografia'/'habilitar_identificacion'
                (true/false), esos valores tienen primera prioridad sobre lo que
                pida la configuracion del modulo de seguridad de la ubicacion.

        return:
            requerimientos (list): Lista de datos requeridos
        """
        try:
            requerimientos = self.get_requerimientos_ubicaciones(self.get_ubicaciones_from_answers(answers))
        except Exception as e:
            print(f"DEBUG REQUERIMIENTOS ERROR: {e}")
            #---Si no se pudo leer la configuracion se conserva el criterio previo
            requerimientos = ['fotografia',]
        if access_pass:
            requerimientos = self.apply_habilitar_overrides(access_pass, requerimientos)
            print("REQUERIMIENTOS", requerimientos)
        return requerimientos

    def apply_habilitar_overrides(self, access_pass, requerimientos):
        """
        Aplica sobre los requerimientos de la ubicacion lo que el pase pida
        explicitamente con 'habilitar_fotografia'/'habilitar_identificacion'.
        Estos campos son primera prioridad: si vienen en true/false en el pase,
        ganan sobre la configuracion de la ubicacion. Si no vienen (el pase no
        manda el campo), se respeta lo que pida la configuracion.

        args:
            access_pass (json): Payload crudo del pase
            requerimientos (list): Requerimientos que pide la configuracion de la ubicacion

        return:
            requerimientos (list): Requerimientos ya con el override aplicado
        """
        requerimientos = set(requerimientos or [])
        overrides = {'fotografia': 'habilitar_fotografia', 'identificacion': 'habilitar_identificacion'}
        for dato, campo in overrides.items():
            valor = access_pass.get(campo)
            print(f"DEBUG APPLY_HABILITAR_OVERRIDES campo={campo} valor={valor!r} tipo={type(valor)}")
            if valor is None:
                continue
            if isinstance(valor, str):
                habilitado = valor.strip().lower() in ('si', 'sí', 'true', '1')
            else:
                habilitado = bool(valor)
            if habilitado:
                requerimientos.add(dato)
            else:
                requerimientos.discard(dato)
        return list(requerimientos)

    def get_requerimientos_ubicaciones(self, ubicaciones=[]):
        """
        Regresa los datos requeridos (fotografia, identificacion) que pide la
        configuracion del modulo de seguridad para las ubicaciones dadas.
        Si el pase es para varias ubicaciones se suman los requerimientos, para
        cumplir con el minimo de cada una. Si ninguna pide requerimientos regresa
        una lista vacia, es decir el visitante no tiene nada que complementar.

        args:
            ubicaciones (str|list): Nombre(s) de la ubicacion

        return:
            requerimientos (list): Lista de datos requeridos
        """
        requerimientos = set()
        config, grupos = self.get_grupos_requisitos_ubicaciones(ubicaciones)
        for grupo in grupos:
            requerimientos.update(self.get_datos_requeridos_grupo(grupo))
        return list(requerimientos)

    def get_tipos_de_pase(self, ubicaciones=[]):
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CONF_PERFILES,
                f"answers.{self.PERFILES_OBJ_ID}.{self.mf['walkin']}": "Si"
            }},
            {'$project': {
                "ubicacion": f"$answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
                "tipo": f"$answers.{self.PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}",
            }},
            {'$group': {
                "_id": {"$ifNull": ["$ubicacion", "General"]},
                "tipos": {"$addToSet": "$tipo"}
            }},
            {'$project': {
                "_id": 0,
                "ubicacion": "$_id",
                "tipos": 1
            }}
        ]
        if isinstance(ubicaciones, str):
            ubicaciones = [ubicaciones,]
        data = self.format_cr(self.cr.aggregate(query))
        if not data:
            return []
        mapped = {
            item.get("ubicacion", "General"): set(item.get("tipos", []))
            for item in data
        }

        tipos_generales = mapped.get("General", set())

        if not ubicaciones:
            return sorted(tipos_generales)

        tipos_por_ubicacion = []

        for u in ubicaciones:
            tipos_especificos = mapped.get(u, set())
            tipos_reales = tipos_especificos | tipos_generales
            tipos_por_ubicacion.append(tipos_reales)

        tipos_comunes = tipos_por_ubicacion[0].copy()

        for t in tipos_por_ubicacion[1:]:
            tipos_comunes &= t
        return sorted(tipos_comunes)


    def get_config_accesos(self):
        response = []
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CONF_ACCESOS,
            **self._get_match_user_id(f"{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}", self.user['user_id']),
        }
        query = [
            {'$match': match_query },
            {"$sort": {"created_at": -1}},
            {'$limit':1},
            {'$project': {
                "usuario":f"$answers.{self.conf_accesos_fields['usuario_cat']}",
                "grupos":f"$answers.{self.conf_accesos_fields['grupos']}",
                "menus": f"$answers.{self.conf_accesos_fields['menus']}",
            }},
            {'$lookup': {
                'from': 'form_answer',
                'pipeline': [
                    {'$match': {
                        'deleted_at': {'$exists': False},
                        'form_id': self.CONF_MODULO_SEGURIDAD,
                    }},
                    {'$project': {
                        "_id": 0,
                        "excluir": f"$answers.{self.f['personalizacion_pases']}",
                        "incluir": f"$answers.{self.f['grupo_incluir']}",
                        "alertas": f"$answers.{self.f['grupo_alertas']}",
                        "requisitos": f"$answers.{self.conf_modulo_seguridad['grupo_requisitos']}",
                    }}
                ],
                'as': 'personalizaciones'
            }},
            {'$unwind': '$personalizaciones'},
            {'$project': {
                "usuario":1,
                "grupos":1,
                "menus":1,
                "exclude_inputs": "$personalizaciones.excluir",
                "include_inputs": "$personalizaciones.incluir",
                "alertas": "$personalizaciones.alertas",
                "requisitos": "$personalizaciones.requisitos",
            }}
        ]

        data = self.format_cr_result(self.cr.aggregate(query),  get_one=True)
        format_data = {}
        if data:
            exclude_inputs = data.get('exclude_inputs', [])
            format_exclude_inputs = self.unlist([i for i in exclude_inputs])

            include_inputs = data.get('include_inputs', [])
            format_include_inputs = self.unlist([i for i in include_inputs])

            alertas = data.get('alertas', [])
            format_alerts = []
            for i in alertas:
                new_item = {}
                new_item[i.get('nombre_alerta')] = {
                    'accion': i.get('accion_alerta', '') if len(i.get('accion_alerta', [])) > 1 else self.unlist(i.get('accion_alerta', [])),
                }
                if 'llamar' in i.get('accion_alerta') or 'sms' in i.get('accion_alerta'):
                    new_item[i.get('nombre_alerta')]['number'] = i.get('llamar_num_alerta', 0000000000)
                if 'email' in i.get('accion_alerta'):
                    new_item[i.get('nombre_alerta')]['email'] = i.get('email_alerta', '')
                format_alerts.append(new_item)

            grupo_requisitos = data.get('requisitos', [])

            format_grupo_requisitos = []
            for req in grupo_requisitos:
                format_grupo_requisitos.append({
                    'envio_por': req.get('envio_por',[]) ,
                    'datos_requeridos': req.get('datos_requeridos',[]) ,
                    'ubicacion': self._flatten_str_list(req.get('ubicacion')),
                    'prefijo_telefonico': self._flatten_scalar(req.get('prefijo_telefonico')),
                    'tolerancia_de_entrada_previa': self._flatten_scalar(req.get('tolerancia_de_entrada_previa')),
                    'tolerancia_de_entrada_posterior': self._flatten_scalar(req.get('tolerancia_de_entrada_posterior')),
                    # Radio "Auto Activacion" (sí/no): pase-entrada ofrece el toggle
                    # "Activar pase por defecto" solo si la ubicación lo tiene en sí.
                    'auto_activacion': self._flatten_scalar(req.get('auto_activacion')) or 'no',
                    # Radio "Acompañantes Requeridos" (sí/no), por ubicación.
                    'acompanantes_requeridos': self._flatten_scalar(req.get('acompanantes_requeridos')) or 'no',
                })
            data.update({
                'exclude_inputs': format_exclude_inputs,
                'include_inputs': format_include_inputs,
                'alertas': format_alerts,
                'requisitos': format_grupo_requisitos,
            })
        data = data or {}
        data['new_user_username'] = self._get_my_username()
        # print(simplejson.dumps(data, indent=4))
        return data

    def _get_my_username(self):
        """Username de login del usuario (Empleados), para el header y Mi perfil.
        No depende de Configuración Accesos: los usuarios del flujo de menús
        no tienen registro ahí."""
        try:
            emp = self.Employee.get_employee_data(user_id=self.user['user_id'], get_one=True, active=False)
        except Exception as e:
            print('get_my_username error', e)
            return ''
        return self.unlist((emp or {}).get('new_user_username') or '') or ''

    def _flatten_scalar(self, value):
        """Quita capas de lista anidadas hasta llegar a un valor plano (no lista)."""
        while isinstance(value, list):
            if not value:
                return None
            value = value[0]
        return value

    def _flatten_str_list(self, value):
        """Aplana cualquier anidamiento a una lista plana de strings no vacios.

        Los campos de catalogo llegan con profundidad variable ("A", ["A"],
        [["A", "B"]]). No sirve `unlist` aqui: colapsa a un escalar, asi que
        pierde las demas ubicaciones cuando el requisito aplica a varias, y
        deja `[]` (no un string) cuando no hay ninguna capturada.
        """
        flat = []
        pending = [value]
        while pending:
            item = pending.pop(0)
            if isinstance(item, (list, tuple)):
                pending = list(item) + pending
            elif isinstance(item, str) and item.strip():
                flat.append(item.strip())
        return flat

    def _flatten_list(self, value):
        """Quita capas de lista anidadas de más hasta llegar a una lista plana de valores."""
        while isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
            value = value[0]
        if not isinstance(value, list):
            value = [value] if value is not None else []
        return value

    def get_permisos_por_perfil(self, perfil):
        if isinstance(perfil, str):
            perfil = [perfil, ]

        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.CONF_PERFILES,
                f"answers.{self.PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}": {"$in": perfil}
            }},
            {'$project': {
                "_id": 0,
                "nombre_permiso": f"$answers.{self.mf['permisos_certificaciones_grupo']}.{self.DEFINICION_REQUERIMIENTOS_OBJ_ID}.{self.mf['nombre_permiso']}",
                "requerimientos_pase": f"$answers.{self.mf['permisos_certificaciones_grupo']}.{self.DEFINICION_REQUERIMIENTOS_OBJ_ID}.{self.mf['requerimientos']}",
                "vigencia_certificado": f"$answers.{self.mf['permisos_certificaciones_grupo']}.{self.DEFINICION_REQUERIMIENTOS_OBJ_ID}.{self.mf['vigencia_certificado']}",
                "vigencia_certificado_en": f"$answers.{self.mf['permisos_certificaciones_grupo']}.{self.DEFINICION_REQUERIMIENTOS_OBJ_ID}.{self.mf['vigencia_certificado_en']}",
            }}
        ]

        data = self.format_cr(self.cr.aggregate(query))
        if not data:
            return []

        permisos = []

        for doc in data:
            nombres = doc.get("nombre_permiso") or []
            requerimientos = doc.get("requerimientos_pase") or []

            vigencia_certificado = self._flatten_scalar(doc.get("vigencia_certificado"))
            vigencia_certificado_en = self._flatten_scalar(doc.get("vigencia_certificado_en"))

            if not isinstance(nombres, list):
                nombres = [nombres]
            if not isinstance(requerimientos, list):
                requerimientos = [requerimientos]

            for i, nombre in enumerate(nombres):
                if not nombre:
                    continue
                reqs = self._flatten_list(requerimientos[i]) if i < len(requerimientos) else []
                permisos.append({
                    "nombre_permiso": nombre,
                    "vigencia_certificado": vigencia_certificado,
                    "vigencia_certificado_en": vigencia_certificado_en,
                    "requerimientos_pase": reqs,
                })

        return permisos

    def get_tipos_de_pase(self, ubicaciones=[], walkin=None):
        match_stage = {
            'deleted_at': {'$exists': False},
            'form_id': self.CONF_PERFILES,
        }

        if walkin is not None:
            match_stage[f"answers.{self.PERFILES_OBJ_ID}.{self.mf['walkin']}"] = walkin

        query = [
            {'$match': match_stage},
            {'$project': {
                "ubicacion": f"$answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
                "tipo": f"$answers.{self.PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}",
            }},
            {'$group': {
                "_id": {"$ifNull": ["$ubicacion", "General"]},
                "tipos": {"$addToSet": "$tipo"}
            }},
            {'$project': {
                "_id": 0,
                "ubicacion": "$_id",
                "tipos": 1
            }}
        ]

        if isinstance(ubicaciones, str):
            ubicaciones = [ubicaciones,]

        data = self.format_cr(self.cr.aggregate(query))
        if not data:
            return []

        mapped = {
            item.get("ubicacion", "General"): set(item.get("tipos", []))
            for item in data
        }

        tipos_generales = mapped.get("General", set())

        if not ubicaciones:
            return sorted(tipos_generales)

        tipos_por_ubicacion = []

        for u in ubicaciones:
            tipos_especificos = mapped.get(u, set())
            tipos_reales = tipos_especificos | tipos_generales
            tipos_por_ubicacion.append(tipos_reales)

        tipos_comunes = tipos_por_ubicacion[0].copy()

        for t in tipos_por_ubicacion[1:]:
            tipos_comunes &= t

        return sorted(tipos_comunes)

    def get_count_ingresos(self, qr_code):
        total_entradas=""
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_ACCESOS,
            f"answers.{self.mf['codigo_qr']}":qr_code
        }
        query = [
            {'$match': match_query },
            {'$project': {
                'folio':'$folio',
                }
            },
            {'$count': 'total_records'}
        ]
        total_entradas = self.format_cr_result(self.cr.aggregate(query))
        if total_entradas:
            total_entradas = total_entradas.pop()
        return total_entradas

    def get_count_ingresos_many(self, qr_codes):
        """ Ingresos por pase en una sola consulta: {qr_code: total}. Los que no tienen ingresos no aparecen."""
        if not qr_codes:
            return {}
        qr_field = f"answers.{self.mf['codigo_qr']}"
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_ACCESOS,
                qr_field: {"$in": list(qr_codes)},
            }},
            {'$group': {'_id': f"${qr_field}", 'total': {'$sum': 1}}},
        ]
        return {r['_id']: r['total'] for r in self.cr.aggregate(query)}

    def get_ultimo_ingreso_many(self, qr_codes):
        """ Ultimo ingreso por pase en una sola consulta: {qr_code: {fecha_entrada, fecha_salida}}.
        Los que no tienen ingresos no aparecen."""
        if not qr_codes:
            return {}
        qr_field = f"answers.{self.mf['codigo_qr']}"
        entrada_field = f"answers.{self.mf['fecha_entrada']}"
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_ACCESOS,
                qr_field: {"$in": list(qr_codes)},
            }},
            {'$sort': {entrada_field: -1}},
            {'$group': {
                '_id': f"${qr_field}",
                'fecha_entrada': {'$first': f"${entrada_field}"},
                'fecha_salida': {'$first': f"$answers.{self.mf['fecha_salida']}"},
            }},
        ]
        return {
            r['_id']: {'fecha_entrada': r.get('fecha_entrada') or "", 'fecha_salida': r.get('fecha_salida') or ""}
            for r in self.cr.aggregate(query)
        }

    def get_pases_padre_many(self, padre_ids):
        """ Datos del pase padre de varios pases en una sola consulta: {padre_id: {...}}."""
        padre_ids = [i for i in set(padre_ids) if i and ObjectId.is_valid(i)]
        if not padre_ids:
            return {}
        visita = self.VISITA_AUTORIZADA_CAT_OBJ_ID
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.PASE_ENTRADA,
                "_id": {"$in": [ObjectId(i) for i in padre_ids]},
            }},
            {'$project': {
                'nombre': {"$ifNull": [f"$answers.{visita}.{self.mf['nombre_visita']}", f"$answers.{self.mf['nombre_pase']}"]},
                'estatus': f"$answers.{self.pase_entrada_fields['status_pase']}",
                'email': {"$ifNull": [f"$answers.{visita}.{self.mf['email_vista']}", f"$answers.{self.mf['email_pase']}"]},
                'telefono': {"$ifNull": [f"$answers.{visita}.{self.mf['telefono']}", f"$answers.{self.mf['telefono_pase']}"]},
                'foto': {'$ifNull': [f"$answers.{visita}.{self.mf['foto']}", f"$answers.{self.pase_entrada_fields['walkin_fotografia']}"]},
                'identificacion': {'$ifNull': [f"$answers.{visita}.{self.mf['identificacion']}", f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"]},
            }},
        ]
        campos = ('foto', 'identificacion', 'nombre', 'estatus', 'telefono', 'email')
        return {str(p['_id']): {c: self.unlist(p.get(c, '')) for c in campos} for p in self.cr.aggregate(query)}

    def get_detail_access_pass(self, qr_code, get_answers=False):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PASE_ENTRADA,
            "_id":ObjectId(qr_code),
        }
        query = [
            {'$match': match_query },
            {'$project':
                {'_id':1,
                'folio': f"$folio",
                'answers':'$answers',
                'ubicacion': f"$answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}",
                'nombre': {"$ifNull":[
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['nombre_visita']}",
                    f"$answers.{self.mf['nombre_pase']}"]},
                'estatus': f"$answers.{self.pase_entrada_fields['status_pase']}",
                'empresa': {"$ifNull":[
                     f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}",
                     f"$answers.{self.mf['empresa_pase']}"]},
                'email':  {"$ifNull":[
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['email_vista']}",
                    f"$answers.{self.mf['email_pase']}"]},
                'telefono': {"$ifNull":[
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['telefono']}",
                    f"$answers.{self.mf['telefono_pase']}"]},
                'curp': f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['curp']}",
                'fecha_de_expedicion': f"$answers.{self.mf['fecha_desde_visita']}",
                'fecha_de_caducidad':{'$ifNull':[
                    f"$answers.{self.mf['fecha_desde_hasta']}",
                    f"$answers.{self.mf['fecha_desde_visita']}",
                    ]
                    },
                'foto': {'$ifNull':[
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['foto']}",
                    f"$answers.{self.pase_entrada_fields['walkin_fotografia']}"]},
                'limite_de_acceso': f"$answers.{self.mf['config_limitar_acceso']}",
                'config_dia_de_acceso': f"$answers.{self.mf['config_dia_de_acceso']}",
                'identificacion': {'$ifNull':[
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['identificacion']}",
                    f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"]},
                'limitado_a_dias':f"$answers.{self.mf['config_dias_acceso']}",
                'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
                'perfil_pase':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}",
                'walkin':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['walkin']}",
                'tipo_de_pase':f"$answers.{self.pase_entrada_fields['perfil_pase']}",
                'tipo_de_comentario': f"$answers.{self.mf['tipo_de_comentario']}",
                'visita_a_nombre':
                     f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}",
                'visita_a_puesto':
                    f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['puesto_empleado']}",
                'visita_a_departamento':
                    f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['departamento_empleado']}",
                'visita_a_user_id':
                    f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['user_id_empleado']}",
                'visita_a_email':
                    f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['email_visita_a']}",
                'visita_a_telefono':
                    f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['telefono_visita_a']}",
                'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
                # 'grupo_commentario_area': f"$answers.{self.mf['grupo_commentario_area']}",
                'grupo_equipos': f"$answers.{self.mf['grupo_equipos']}",
                'grupo_vehiculos': f"$answers.{self.mf['grupo_vehiculos']}",
                'grupo_instrucciones_pase': f"$answers.{self.mf['grupo_instrucciones_pase']}",
                'comentario': f"$answers.{self.mf['grupo_instrucciones_pase']}",
                'codigo_qr': f"$answers.{self.mf['codigo_qr']}",
                'qr_pase': f"$answers.{self.mf['qr_pase']}",
                'tema_cita': f"$answers.{self.pase_entrada_fields['tema_cita']}",
                'descripcion': f"$answers.{self.pase_entrada_fields['descripcion']}",
                'link': f"$answers.{self.pase_entrada_fields['link']}",
                'google_wallet_pass_url': f"$answers.{self.pase_entrada_fields['google_wallet_pass_url']}",
                'apple_wallet_pass': f"$answers.{self.pase_entrada_fields['apple_wallet_pass']}",
                'pdf_to_img': f"$answers.{self.pase_entrada_fields['pdf_to_img']}",
                'acepto_aviso_privacidad': f"$answers.{self.pase_entrada_fields['acepto_aviso_privacidad']}",
                'acepto_aviso_datos_personales': f"$answers.{self.pase_entrada_fields['acepto_aviso_datos_personales']}",
                'conservar_datos_por': f"$answers.{self.pase_entrada_fields['conservar_datos_por']}",
                'ubicaciones': f"$answers.{self.pase_entrada_fields['ubicaciones']}",
                'habilitar_vehiculo': {"$ifNull": [f"$answers.{self.pase_entrada_fields['habilitar_vehiculo']}", True]},
                'habilitar_fotografia': {"$ifNull": [f"$answers.{self.pase_entrada_fields['habilitar_fotografia']}", True]},
                'habilitar_identificacion': {"$ifNull": [f"$answers.{self.pase_entrada_fields['habilitar_identificacion']}", True]},
                'tipo_visita_pase': f"$answers.{self.mf['tipo_visita_pase']}",     
                'hora_entrada_pase': f"$answers.{self.mf['hora_entrada_pase']}",
                'acompanantes': f"$answers.{self.pase_entrada_fields['acompanantes']}",       
                'acompanantes_grupo': f"$answers.{self.pase_entrada_fields['acompanantes_grupo']}",       
                'url_padre': f"$answers.{self.pase_entrada_fields['url_padre']}",       
                },
            },
            {'$sort':{'created_at':-1}},
        ]
        res = self.cr.aggregate(query)
        
        x = {}
        for x in res:
            if get_answers:
                x['answers'] = x.get('answers',{})
            visita_a =[]
            x['_id'] = str(x.pop('_id'))
            v = x.pop('visita_a_nombre') if x.get('visita_a_nombre') else []
            d = x.get('visita_a_departamento',[])
            p = x.get('visita_a_puesto',[])
            e =  x.get('visita_a_user_id',[])
            u =  x.get('visita_a_email',[])
            f =  x.get('visita_a_telefono',[])
            x['empresa'] = self.unlist(x.get('empresa',''))
            x['url_padre']= self.unlist(x.get('url_padre',''))
            x['walkin']=self.unlist(x.get('walkin', ''))
            # Si es un pase hijo, ir a buscar el link del pase padre
            if x.get('url_padre'):
                padre_id_match = re.search(r'/records/detail/([a-fA-F0-9]{24})', x['url_padre'])
                if padre_id_match:
                    padre_id = padre_id_match.group(1)
                    try:
                        padre_query = [
                            {'$match': {
                                "_id": ObjectId(padre_id),
                                "form_id": self.PASE_ENTRADA,
                                "deleted_at": {"$exists": False},
                            }},
                            {'$project': {
                                '_id': 1,
                                'link': f"$answers.{self.pase_entrada_fields['link']}",
                                'estatus_pase_padre': f"$answers.{self.pase_entrada_fields['status_pase']}",
                            }},
                        ]
                        padre_res = list(self.cr.aggregate(padre_query))
                        if padre_res:
                            x['link_padre'] = padre_res[0].get('link', '')
                            x['estatus_pase_padre'] = padre_res[0].get('estatus_pase_padre', '')
                        else:
                            x['link_padre'] = ''
                            x['estatus_pase_padre'] = ''
                    except Exception as e:
                        print(f"Error obteniendo link del pase padre {padre_id}: {e}")
                        x['link_padre'] = ''
                        x['estatus_pase_padre'] = ''
                else:
                    x['link_padre'] = ''
                    x['estatus_pase_padre'] = ''

            x['email'] =self.unlist(x.get('email',''))
            x['telefono'] = self.unlist(x.get('telefono',''))
            x['curp'] = self.unlist(x.get('curp',''))
            x['motivo_visita'] = self.unlist(x.get('motivo_visita',''))
            x['habilitar_vehiculo']=x.get('habilitar_vehiculo',False)
            x['habilitar_fotografia']= x.get('habilitar_fotografia', False)
            x['habilitar_identificacion']=x.get('habilitar_identificacion', False)
            x['acompanantes']=x.get('acompanantes',0)
            x['tipo_visita_pase']= x.get('tipo_visita_pase')
            for idx, nombre in enumerate(v):
                emp = {'nombre': nombre}
                if d:
                    emp.update({'departamento': d[idx].pop(0) if idx < len(d) and d[idx] else ""})
                if p:
                    emp.update({'puesto': p[idx].pop(0) if idx < len(p) and p[idx] else ""})
                if e:
                    emp.update({'user_id': e[idx].pop(0) if idx < len(e) and e[idx] else ""})
                if u:
                    emp.update({'email': u[idx].pop(0) if idx < len(u) and u[idx] else ""})
                if f:
                    emp.update({'telefono': f[idx].pop(0) if idx < len(f) and f[idx] else ""})
                visita_a.append(emp)
            x['visita_a'] = visita_a
            perfil_pase = x.pop('perfil_pase') if x.get('perfil_pase') else []

            perfil_pase = self._labels(perfil_pase, self.mf)
            if x.get('fecha_de_caducidad') == "":
                x['fecha_de_caducidad'] = x.get('fecha_de_expedicion')
            if perfil_pase:
                x['tipo_de_pase'] = perfil_pase.pop('nombre_perfil')
                empresa = x.get('empresa')
                x['certificaciones'] = self.format_perfil_pase(perfil_pase, x['curp'], empresa)
            x['grupo_areas_acceso'] = self._labels_list(x.pop('grupo_areas_acceso',[]), self.mf)
            x['grupo_instrucciones_pase'] = self._labels_list(x.pop('grupo_instrucciones_pase',[]), self.mf)
            x['grupo_equipos'] = self._labels_list(x.pop('grupo_equipos',[]), self.mf)
            for equipo in x['grupo_equipos']:
                if isinstance(equipo, dict) and equipo.get('tipo_equipo_pase'):
                    equipo['tipo_equipo'] = equipo.pop('tipo_equipo_pase')
            x['grupo_vehiculos'] = self._labels_list(x.pop('grupo_vehiculos',[]), self.mf)
            ubicaciones_full_info = x.get('ubicaciones', [])
            x['ubicacion'] = [x.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(self.Location.f['location']) for x in ubicaciones_full_info]
            ubicaciones = x.get('ubicaciones', [])
            ubicaciones_format = []
            for ubicacion in ubicaciones:
                ubicaciones_format.append(ubicacion.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(self.mf['ubicacion'], ''))
            x['ubicaciones'] = ubicaciones_format
            x['ubicaciones_geolocation'] = {
                x.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(self.Location.f['location']): self.unlist(x.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(self.f['address_geolocation']))
                for x in ubicaciones_full_info
            }
            x['acompanantes_grupo'] = x.get('answers', {}).get(self.pase_entrada_fields['acompanantes_grupo'], [])
            self._hidratar_acompanantes([x])
        print(simplejson.dumps(x, indent=4))
        if not x:
            self.LKFException({'title':'Advertencia', 'msg':'Este pase fue eliminado o no pertenece a esta organizacion.'})
        return x

    def get_ids_labels(self, data):
        return data

    @get_mongo_string_list
    def get_employees_names(self):
        return {
            "form_id": self.EMPLEADOS,
            "project": {
                "value": f"$answers.{self.mf['nombre_empleado']}"
            }
        }

    def get_employees_data(self, names=None, user_id=None, username=None, email=None,  get_one=False):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.EMPLEADOS,
            }
        if names:
            match_query.update(self._get_match_q(self.f['worker_name'], names))
        if user_id:
            match_query.update(self._get_match_user_id(f"{self.USUARIOS_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id))
        if username:
            match_query.update(self._get_match_q(self.f['username'], username))
        if email:
            match_query.update(self._get_match_q(self.employee_fields['usuario_email'], email))
        query = [
            {'$match': match_query },
            {'$project': self.project_format(self.employee_fields)},
            {'$sort':{'worker_name':1}},
            ]
        res = self.format_cr_result(self.cr.aggregate(query), get_one=get_one)
        return res

    def get_employee_checkin_status(self, user_ids, as_shift=False,  **kwargs):
        query = []
        if kwargs.get('user_id'):
            user_id = kwargs['user_id']
        else:
            user_id = self.user.get('user_id')
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            }
        unwind = {'$unwind': f"$answers.{self.f['guard_group']}"}
        query = [{'$match': match_query }, unwind ]

        unwind_query = {f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}": {"$exists":True}}
        if as_shift:
            match_query.update(self.owner_match(user_id))
            query = [
                {'$match': match_query },
                {'$sort':{'created_at':-1}},
                {'$limit':1},
                unwind
                ]
        else:
            if type(user_ids) == list:
                unwind_query.update({f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}": {"$in": user_ids}})
            else:
                unwind_query.update({f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}": user_ids })
        query += [ {'$match': unwind_query }]
        query += [
            {'$addFields': {
                'priority': {
                    '$cond': [{'$eq': [f"$answers.{self.f['guard_group']}.{self.f['checkin_status']}", 'entrada']}, 1, 0]
                }
            }},
            {'$project':
                {'_id': 1,
                    'folio': "$folio",
                    'created_at': "$created_at",
                    'name': f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.f['worker_name_jefes']}",
                    'user_id': {"$first":f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}"},
                    'location': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['ubicacion']}",
                    'area': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_area']}",
                    'checkin_date': f"$answers.{self.f['guard_group']}.{self.f['checkin_date']}",
                    'checkout_date': f"$answers.{self.f['guard_group']}.{self.f['checkout_date']}",
                    'checkin_status': f"$answers.{self.f['guard_group']}.{self.f['checkin_status']}",
                    'checkin_position': f"$answers.{self.f['guard_group']}.{self.f['checkin_position']}",
                    'nombre_suplente': f"$answers.{self.f['guard_group']}.{self.checkin_fields['nombre_suplente']}",
                    'priority': '$priority'
                    }
            },
            {'$sort':{'priority':-1, 'created_at':-1}},
            {'$group':{
                '_id':{
                    'user_id':'$user_id',
                    },
                'name':{'$first':'$name'},
                'location':{'$first':'$location'},
                'area':{'$first':'$area'},
                'checkin_date':{'$first':'$checkin_date'},
                'checkout_date':{'$first':'$checkout_date'},
                'checkin_status':{'$first':'$checkin_status'},
                'checkin_position':{'$first':'$checkin_position'},
                'folio':{'$first':'$folio'},
                'id_register':{'$first':'$_id'},
                'nombre_suplente':{'$first':'$nombre_suplente'}
            }},
            {'$project':{
                '_id':0,
                'user_id':'$_id.user_id',
                'name':'$name',
                'location':'$location',
                'area':'$area',
                'checkin_date':'$checkin_date',
                'checkout_date':'$checkout_date',
                'checkin_status': {'$cond': [ {'$eq':['$checkin_status','entrada']},'in','out']},
                'checkin_position':'$checkin_position',
                'folio':'$folio',
                'id_register':'$id_register',
                'nombre_suplente':'$nombre_suplente'
            }}
            ]
        data = self.format_cr(self.cr.aggregate(query))
        res = {}
        for rec in data:
            status = 'in' if rec.get('checkin_status') in ['in','entrada'] else 'out'
            user_id = rec.get('user_id') or 0
            res[int(user_id)] = {
                'status':status,
                'name': rec.get('name'),
                'folio': rec.get('folio'),
                '_id': str(rec.get('id_register')),
                'user_id': rec.get('user_id'),
                'location':rec.get('location'),
                'area':rec.get('area'),
                'checkin_date':rec.get('checkin_date'),
                'checkout_date':rec.get('checkout_date'),
                'checkin_position':rec.get('checkin_position'),
                'nombre_suplente':rec.get('nombre_suplente',"")
                }
        return res

    def get_checkin_by_id(self, _id=None, folio=None):
        # Obtiene el registro de check-in por ID o folio.

        if not _id or not folio:
            msg = "An _id or a folio is required to get the record"
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            }
        if _id:
            match_query.update({"_id":ObjectId(_id)})
        elif folio:
            match_query.update({"folio":folio})
        query = [
            {'$match': match_query },
            {'$project': self.proyect_format(self.checkin_fields)},
            {'$sort':{'updated_at':-1}},
            {'$limit':1}
            ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def get_last_checkin(self, location, area):
        # Obtiene el último registro de check-in por ubicación y área.

        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            f"answers.{self.checkin_fields['cat_location']}":location,
            f"answers.{self.checkin_fields['cat_area']}":area,
            }
        query = [
            {'$match': match_query },
            {'$project': self.project_format(self.checkin_fields)},
            {'$sort':{'created_at':-1}},
            {'$limit':1}
            ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def get_guard_last_checkin(self, user_ids):
        '''
            Se realiza busqued del ulisto registro de checkin de un usuario
        '''
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            }
        unwind_query = {
            f"answers.{self.f['guard_group']}.{self.checkin_fields['checkin_status']}": "entrada"
        }
        if user_ids and type(user_ids) == list:
            if len(user_ids) == 1:
                #hace la busqueda por directa, para optimizar recuros
                user_ids = user_ids[0]
            else:
                #hace busqueda en lista de opciones
                match_query.update({
                    f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.f['user_id_jefes']}":{'$in':user_ids}
                    })
        if user_ids and type(user_ids) == int:
            unwind_query.update({
                f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.f['user_id_jefes']}":user_ids
                })
        if not unwind_query:
            return self.LKFException({"msg":f"Algo salio mal al intentar buscar el checkin del los ids: {user_ids}"})
        query = [
            {'$match': match_query },
            {'$unwind': f"$answers.{self.f['guard_group']}"},
            {'$match':unwind_query},
            {'$project': self.project_format(self.checkin_fields)},
            {'$sort':{'created_at':-1}},
            {'$limit':1}
            ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def get_last_user_move(self, qr, location, record_id=None):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_ACCESOS,
            f"answers.{self.mf['codigo_qr']}":qr,
        }
        if record_id:
            if not ObjectId.is_valid(record_id):
                self.LKFException({"status_code":400, "msg":"El registro indicado no es válido."})
            match_query["_id"] = ObjectId(record_id)
        res = self.cr.find(
            match_query,
            {
                'folio':'$folio',
                'status_visita': f"$answers.{self.bitacora_fields['status_visita']}",
                'checkin_date': f"$answers.{self.bitacora_fields['fecha_entrada']}",
                'checkout_date': f"$answers.{self.bitacora_fields['fecha_salida']}",
                'gafete_id': f"$answers.{self.GAFETES_CAT_OBJ_ID}.{self.gafetes_fields['gafete_id']}",
                'gafete_id': f"$answers.{self.GAFETES_CAT_OBJ_ID}.{self.gafetes_fields['gafete_id']}",
                'locker_id': f"$answers.{self.LOCKERS_CAT_OBJ_ID}.{self.mf['locker_id']}",
                'ubicacion_entrada': f"$answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}",
                'status_gafete':f"$answers.{self.bitacora_fields['status_gafete']}"
                }
            ).sort([
                (f"answers.{self.bitacora_fields['fecha_entrada']}", -1),
                ('_id', -1),
            ]).limit(1)
        return self.format_cr(res, get_one=True)
        # return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def perdidos_search_fields(self):
        pf = self.perdidos_fields
        estatus = f"answers.{pf['estatus_perdido']}"
        # Llaves = las del panel de filtros (filters.py).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'articulo_perdido': {'label': 'Nombre', 'paths': [f"answers.{pf['articulo_perdido']}"]},
            'articulo': {'label': 'Artículo', 'paths': [f"answers.{pf['articulo_seleccion_catalog']}.{pf['articulo_seleccion']}"]},
            'categoria': {'label': 'Categoría', 'paths': [f"answers.{pf['tipo_articulo_catalog']}.{pf['tipo_articulo_perdido']}"]},
            'estatus_p': {
                'label': 'Estatus',
                'paths': [estatus],
                'options': lambda: self.facet_distinct_options(self.BITACORA_OBJETOS_PERDIDOS, estatus),
            },
            'color': {'label': 'Color', 'paths': [f"answers.{pf['color_perdido']}"]},
            'area_paqueteria': {'label': 'Área', 'paths': [f"answers.{pf['area_catalog']}.{pf['area_perdido']}"]},
            'descripcion': {'label': 'Descripción', 'paths': [f"answers.{pf['descripcion']}"]},
        }

    def perdidos_base_match(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[]):
        ubicacion = f"answers.{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}.{self.mf['ubicacion']}"
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_OBJETOS_PERDIDOS,
        }
        if location:
            match_query[ubicacion] = location
        if locations:
            match_query[ubicacion] = {"$in": locations}
        if area:
            match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}.{self.mf['nombre_area_salida']}"] = area
        if status:
            match_query[f"answers.{self.perdidos_fields['estatus_perdido']}"] = status
        return self.facet_date_match(match_query, f"answers.{self.perdidos_fields['date_hallazgo_perdido']}", dateFrom, dateTo, filterDate)

    def get_search_fields_perdidos(self):
        return self.search_fields_config(self.perdidos_search_fields())

    def get_search_counts_perdidos(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[], facets=[], candidates=[]):
        base_match = self.perdidos_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        return self.count_facet_candidates(base_match, self.perdidos_search_fields(), facets, candidates)

    def get_list_article_lost(self, location, area, status=None, dateFrom="", dateTo="", filterDate="", limit=None, skip=0, locations=[], facets=[]):
        match_query = self.perdidos_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        facet_conditions = self.build_facets_match(self.perdidos_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        project = {
            "folio":"$folio",
            'created_at':'$created_at',
            'estatus_perdido':f"$answers.{self.perdidos_fields['estatus_perdido']}",
            'date_hallazgo_perdido':f"$answers.{self.perdidos_fields['date_hallazgo_perdido']}",
            'ubicacion_perdido':f"$answers.{self.perdidos_fields['ubicacion_catalog']}.{self.perdidos_fields['ubicacion_perdido']}",
            'area_perdido': f"$answers.{self.perdidos_fields['area_catalog']}.{self.perdidos_fields['area_perdido']}",
            'color_perdido':f"$answers.{self.perdidos_fields['color_perdido']}",
            'articulo_perdido':f"$answers.{self.perdidos_fields['articulo_perdido']}",
            'tipo_articulo_perdido':f"$answers.{self.perdidos_fields['tipo_articulo_catalog']}.{self.perdidos_fields['tipo_articulo_perdido']}",
            'articulo_seleccion':f"$answers.{self.perdidos_fields['articulo_seleccion_catalog']}.{self.perdidos_fields['articulo_seleccion']}",
            'foto_perdido':f"$answers.{self.perdidos_fields['foto_perdido']}",
            'descripcion':f"$answers.{self.perdidos_fields['descripcion']}",
            'comentario_perdido':f"$answers.{self.perdidos_fields['comentario_perdido']}",
            'quien_entrega_interno':f"$answers.{self.perdidos_fields['quien_entrega_catalog']}.{self.perdidos_fields['quien_entrega_interno']}",
            'quien_entrega':f"$answers.{self.perdidos_fields['quien_entrega']}",
            'quien_entrega_externo':f"$answers.{self.perdidos_fields['quien_entrega_externo']}",
            'recibe_perdido':f"$answers.{self.perdidos_fields['recibe_perdido']}",
            'telefono_recibe_perdido':f"$answers.{self.perdidos_fields['telefono_recibe_perdido']}",
            'identificacion_recibe_perdido':f"$answers.{self.perdidos_fields['identificacion_recibe_perdido']}",
            'foto_recibe_perdido':f"$answers.{self.perdidos_fields['foto_recibe_perdido']}",
            'date_entrega_perdido':f"$answers.{self.perdidos_fields['date_entrega_perdido']}",
            'locker_perdido':f"$answers.{self.perdidos_fields['locker_catalog']}.{self.perdidos_fields['locker_perdido']}",
        }

        if limit is not None:
            return self.facet_paginated(match_query, project, limit, skip)

        # Formato anterior (lista; sin fecha, solo los últimos 25) para quien
        # todavía no pagina: front desplegado y app móvil.
        query = [
            {'$match': match_query },
            {'$project': project},
            {'$sort':{'created_at':-1}},
        ]
        if not filterDate:
            query.append(
                {"$limit":25}
            )
        return self.format_cr_result(self.cr.aggregate(query))

    # ---------------------------------------------------------------------
    # Buscador avanzado (facets). Cada vista define sus campos buscables como
    # {key: {label, paths, options?}}; el front recibe esa config y manda
    # facets = [{key, values, exact}]. AND entre facets, OR entre valores y
    # entre las rutas de un mismo campo. Con options el campo es tipo "enum".
    # ---------------------------------------------------------------------
    FACET_ACCENTS = {
        'a': 'aáàäâAÁÀÄÂ', 'e': 'eéèëêEÉÈËÊ', 'i': 'iíìïîIÍÌÏÎ',
        'o': 'oóòöôOÓÒÖÔ', 'u': 'uúùüûUÚÙÜÛ', 'n': 'nñNÑ',
    }

    def facet_regex(self, value):
        """Patrón contains que ignora acentos ("lucia" encuentra "Lucía")."""
        base = unicodedata.normalize('NFD', str(value).strip().lower())
        base = ''.join(c for c in base if unicodedata.category(c) != 'Mn')
        # "_" y espacio son equivalentes (muchos valores se guardan como "dia_de_la_semana").
        return ''.join(
            f"[{self.FACET_ACCENTS[c]}]" if c in self.FACET_ACCENTS
            else "[ _]" if c in " _"
            else re.escape(c)
            for c in base
        )

    def build_facets_match(self, fields_def, facets):
        """Regresa la lista de condiciones (para un $and) de los facets válidos."""
        conditions = []
        for facet in facets or []:
            field = fields_def.get(facet.get('key'))
            values = [v for v in (facet.get('values') or []) if str(v).strip()]
            if not field or not values:
                continue
            # exact = el valor completo (opciones del panel o de un enum), sin
            # importar mayúsculas ni acentos; si no, "contiene".
            # 'value_match': condición propia por valor exacto (ej. "con incidencias" Si/No).
            value_match = field.get('value_match')
            if facet.get('exact') and value_match:
                conds = [value_match[str(v).strip().lower()] for v in values if str(v).strip().lower() in value_match]
                if conds:
                    conditions.append(conds[0] if len(conds) == 1 else {'$or': conds})
                continue
            wrap = (lambda p: f"^{p}$") if facet.get('exact') else (lambda p: p)
            ors = [
                {path: {'$regex': wrap(self.facet_regex(v)), '$options': 'i'}}
                for path in field['paths'] for v in values
            ]
            # 'missing': valor que el listado muestra cuando el campo viene vacío
            # (ej. tipo_rondin vacío = "qr"); al filtrar por él también cuentan los vacíos.
            missing = field.get('missing')
            if facet.get('exact') and missing and any(self.facet_regex(v) == self.facet_regex(missing) for v in values):
                ors += [{path: {'$in': [None, '']}} for path in field['paths']]
            conditions.append(ors[0] if len(ors) == 1 else {'$or': ors})
        return conditions

    def search_fields_config(self, fields_def):
        """Config pública de los campos para el front (sin las rutas de Mongo)."""
        config = []
        for key, field in fields_def.items():
            options = field.get('options')
            if callable(options):
                options = options()
            item = {'key': key, 'label': field['label'], 'type': 'enum' if options else 'text'}
            if options:
                item['options'] = options
            config.append(item)
        return config

    def facet_distinct_options(self, form_id, path, labels=None, order=None):
        """Opciones de un campo enum a partir de los valores que ya existen en la forma.
        labels: etiqueta por valor (si no, capitalizado); order: valores que van primero."""
        values = self.cr.distinct(path, {'form_id': form_id, 'deleted_at': {'$exists': False}})
        values = sorted({str(v) for v in values if v not in (None, '')})
        if order:
            values.sort(key=lambda v: (order.index(v) if v in order else len(order), v))
        labels = labels or {}
        return [{'value': v, 'label': labels.get(v, v.capitalize().replace('_', ' '))} for v in values]

    def facet_list_page(self, match_query, project, sort, limit, skip, format_record=None):
        """Igual que facet_paginated pero con orden propio y formato por registro."""
        limit = int(limit) or 25
        skip = int(skip or 0)
        count = list(self.cr.aggregate([{'$match': match_query}, {'$count': 'total'}]))
        total = count[0]['total'] if count else 0
        records = self.format_cr_result(self.cr.aggregate([
            {'$match': match_query}, {'$project': project}, {'$sort': sort},
            {'$skip': skip}, {'$limit': limit},
        ]))
        if format_record:
            records = [format_record(r) for r in records]
        return {
            'records': records,
            'total_records': total,
            'total_pages': ceil(total / limit) if limit else 1,
            'actual_page': (skip // limit) + 1,
            'records_on_page': len(records),
        }

    def facet_date_match(self, match_query, path, dateFrom="", dateTo="", filterDate="", zona=None):
        """Mismo criterio de fechas que los listados: filterDate != "range" usa el
        periodo (today, this_week...) en la zona del usuario; "" = sin fecha.
        Las fechas se guardan como "AAAA-MM-DD HH:MM:SS" y se comparan como texto:
        un dateTo de solo día ("AAAA-MM-DD") se extiende al final de ese día."""
        if filterDate != "range":
            dateFrom, dateTo = None, None
            if filterDate:
                if not zona:
                    user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
                    zona = user_data.get('timezone', 'America/Monterrey')
                dateFrom, dateTo = self.get_range_dates(filterDate, zona)
            dateFrom = str(dateFrom) if dateFrom else ""
            dateTo = str(dateTo) if dateTo else ""
        elif dateTo and len(dateTo) == 10:
            dateTo = f"{dateTo} 23:59:59"
        if dateFrom and dateTo:
            match_query[path] = {"$gte": dateFrom, "$lte": dateTo}
        elif dateFrom:
            match_query[path] = {"$gte": dateFrom}
        elif dateTo:
            match_query[path] = {"$lte": dateTo}
        return match_query

    def facet_paginated(self, match_query, project, limit, skip, format_record=None):
        """Listado paginado con total, ordenado del más reciente al más viejo."""
        limit = int(limit) or 25
        skip = int(skip or 0)
        count = list(self.cr.aggregate([{'$match': match_query}, {'$count': 'total'}]))
        total = count[0]['total'] if count else 0
        records = self.format_cr_result(self.cr.aggregate([
            {'$match': match_query},
            {'$project': project},
            {'$sort': {'created_at': -1}},
            {'$skip': skip},
            {'$limit': limit},
        ]))
        if format_record:
            records = [format_record(r) for r in records]
        return {
            'records': records,
            'total_records': total,
            'total_pages': ceil(total / limit) if limit else 1,
            'actual_page': (skip // limit) + 1,
            'records_on_page': len(records),
        }

    def count_facet_candidates(self, base_match, fields_def, facets, candidates, stages=()):
        """Cuántos registros daría agregar cada candidato {key, value, exact} a
        los facets actuales. Un solo aggregate con un $count por candidato.
        stages: etapas previas al conteo (ej. $unwind para contar por vehículo)."""
        if not candidates:
            return []
        branches = {}
        for i, cand in enumerate(candidates):
            extra = {'key': cand.get('key'), 'values': [cand.get('value')], 'exact': cand.get('exact')}
            conditions = self.build_facets_match(fields_def, list(facets or []) + [extra])
            branches[f"c{i}"] = [{'$match': {'$and': conditions} if conditions else {}}, {'$count': 'n'}]
        result = list(self.cr.aggregate([{'$match': base_match}, *stages, {'$facet': branches}]))
        row = result[0] if result else {}
        return [(row.get(f"c{i}") or [{}])[0].get('n', 0) for i in range(len(candidates))]

    def concesionados_search_fields(self):
        grupo = self.cons_f['grupo_equipos']
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'nombre_equipo': {'label': 'Nombre del equipo', 'paths': [f"answers.{grupo}.{self.cons_f['nombre_equipo']}"]},
            'categoria_equipo_concesion': {'label': 'Categoría', 'paths': [f"answers.{grupo}.{self.cons_f['categoria_equipo_concesion']}"]},
            'status_concesion': {
                'label': 'Estado',
                'paths': [f"answers.{self.cons_f['status_concesion']}"],
                'options': [
                    {'value': 'abierto', 'label': 'Abierto', 'color': '#DC2626'},
                    {'value': 'parcial', 'label': 'Parcial', 'color': '#F59E0B'},
                    {'value': 'devuelto', 'label': 'Devuelto', 'color': '#16A34A'},
                ],
            },
            'persona_nombre_concesion': {'label': 'Empleado', 'paths': [
                f"answers.{self.cons_f['persona_nombre_concesion']}",
                f"answers.{self.cons_f['persona_nombre_otro']}",
            ]},
            'created_by': {'label': 'Creado por', 'paths': ['user_name']},
            # La llave es la que usa el panel de filtros (filters.py).
            'area_paqueteria': {'label': 'Área', 'paths': [f"answers.{self.cons_f['caseta_concesion']}"]},
        }

    def get_search_fields_concesionados(self):
        return self.search_fields_config(self.concesionados_search_fields())

    def get_search_counts_concesionados(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[], facets=[], candidates=[]):
        base_match = self.concesionados_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        return self.count_facet_candidates(base_match, self.concesionados_search_fields(), facets, candidates)

    def concesionados_base_match(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[]):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CONCESSIONED_ARTICULOS,
        }
        if location:
             match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}"] = location
        if locations:
             match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}"] = {"$in": locations}
        if area:
             match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area_salida']}"] = area
        if status:
             match_query[f"answers.{self.cons_f['status_concesion']}"] = status
        return self.facet_date_match(match_query, f"answers.{self.cons_f['fecha_concesion']}", dateFrom, dateTo, filterDate)

    def get_list_articulos_concesionados(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", limit=25, skip=0, locations=[], search="", search_fields=[], facets=[]):
        match_query = self.concesionados_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        # Buscador avanzado: facets. search/search_fields se queda mientras el
        # front desplegado siga usando el buscador anterior.
        facet_conditions = self.build_facets_match(self.concesionados_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        if search:
            pattern = re.escape(search.strip())
            searchable_fields = {
                "folio": "folio",
                "user_name": "user_name",
                "creado_por": "user_name",
                "status_concesion": f"answers.{self.cons_f['status_concesion']}",
                "nombre_equipo": f"answers.{self.cons_f['grupo_equipos']}.{self.cons_f['nombre_equipo']}",
                "marca_equipo_concesion": f"answers.{self.cons_f['grupo_equipos']}.{self.cons_f['marca_equipo_concesion']}",
                "categoria_equipo_concesion": f"answers.{self.cons_f['grupo_equipos']}.{self.cons_f['categoria_equipo_concesion']}",
                "persona_nombre_concesion": f"answers.{self.cons_f['persona_nombre_concesion']}",
                "persona_nombre_otro": f"answers.{self.cons_f['persona_nombre_otro']}",
                "observacion_concesion": f"answers.{self.cons_f['observacion_concesion']}",
            }
            # Llaves desconocidas se ignoran; si no queda ninguna válida se busca
            # en todos los campos (un $or vacío lo rechaza Mongo).
            fields_to_search = [searchable_fields[f] for f in search_fields if f in searchable_fields]
            if not fields_to_search:
                fields_to_search = list(searchable_fields.values())
            match_query["$or"] = [{field: {"$regex": pattern, "$options": "i"}} for field in fields_to_search]


        count_result = self.format_cr(self.cr.aggregate([
            {'$match': match_query},
            {'$count': 'total'},
        ]))
        total_count = count_result[0]['total'] if count_result else 0
        current_page = (skip // limit) + 1
        total_pages = ceil(total_count / limit) if limit else 1

        query = [
            {'$match': match_query },
            # {'$unwind':f"$answers.{self.cons_f['grupo_equipos']}"},
            {'$project': {
                "_id" : "$_id",
                'created_at':'$created_at',
                "folio": "$folio",
                "created_at":"$created_at",
                "created_by":"$user_name",
                "answers":"$answers",
            }},
            {'$sort':{'created_at':-1}},
            {'$skip': skip},
            {'$limit': limit},
        ]

        result = self.format_cr_result(self.cr.aggregate(query), ids_label_dct=self.cons_f)
        for item in result:
            item = self.procesar_devoluciones_item(item)

            item['firma'] = {}
            if item.get('file_url'):
                item['firma']['file_url'] = item.pop('file_url')
            if item.get('file_name'):
                item['firma']['file_name'] = item.pop('file_name')
        return {
            'records': result,
            'total_records': total_count,
            'total_pages': total_pages,
            'actual_page': current_page,
            'records_on_page': len(result),
        }

    def revisar_disponibilidad_art_concesionado(self, tipo=""):
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.CONCESSIONED_ARTICULOS,
            f"answers.{self.cons_f['status_concesion']}": {"$in": ["abierto", "parcial"]},
        }
        if tipo:
            # Igualdad exacta: el nombre del equipo debe coincidir tal cual (incluye mayusculas)
            match_query[f"answers.{self.cons_f['grupo_equipos']}"] = {
                "$elemMatch": {
                    self.cons_f['nombre_equipo']: tipo.strip(),
                    self.cons_f['status_concesion_equipo']: {"$ne": "devuelto"},
                }
            }

        query = [
            {'$match': match_query},
            {'$project': {
                "_id": "$_id",
                "folio": "$folio",
                "created_at": "$created_at",
                "created_by": "$user_name",
                "answers": "$answers",
            }},
            {'$sort': {'created_at': -1}},
        ]
        result = self.format_cr_result(self.cr.aggregate(query), ids_label_dct=self.cons_f)
        for item in result:
            item = self.procesar_devoluciones_item(item)
        print(simplejson.dumps(result, indent=4))
        return result

    def get_list_rondines(self, prioridades=[], dateFrom='', dateTo='', filterDate=""):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_RONDINES
        }
        # if location:
        #     match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}":location})
        # if area:
        #     match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area']}":area})
        # if prioridades:
        #     match_query[f"answers.{self.bitacora_fields['status_visita']}"] = {"$in": prioridades}

        user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
        zona = user_data.get('timezone','America/Monterrey')

        if filterDate != "range":
            dateFrom, dateTo = self.get_range_dates(filterDate,zona)

            if dateFrom:
                dateFrom = str(dateFrom)
            if dateTo:
                dateTo = str(dateTo)

        if dateFrom and dateTo:
           match_query.update({
                f"answers.{self.f['fecha_inicio_rondin']}": {"$gte": dateFrom, "$lte": dateTo},
            })
        elif dateFrom:
            match_query.update({
                f"answers.{self.f['fecha_inicio_rondin']}": {"$gte": dateFrom}
            })
        elif dateTo:
            match_query.update({
                f"answers.{self.f['fecha_inicio_rondin']}": {"$lte": dateTo}
            })

        proyect_fields ={
            '_id': 1,
            'folio': "$folio",
            'duracion_rondin': f"$answers.{self.f['duracion_rondin']}",
            'duracion_traslado_area':f"$answers.{self.f['duracion_traslado_area']}",
            'fecha_inspeccion_area':f"$answers.{self.f['fecha_inspeccion_area']}",
            'fecha_programacion':f"$answers.{self.f['fecha_programacion']}",
            'fecha_inicio_rondin':f"$answers.{self.f['fecha_inicio_rondin']}",
            'areas_del_rondin':f"$answers.{self.f['areas_del_rondin']}",

            # 'areas_del_rondin': '66462aa5d4a4af2eea07e0d1',
            # 'comentario_area_rondin': '66462b9d7124d1540f962088',
            # 'comentario_check_area': '681144fb0d423e25b42818d4',
            # 'estatus_del_recorrido': '6639b2744bb44059fc59eb62',
            # 'fecha_hora_inspeccion_area': '6760a908a43b1b0e41abad6b',
            # 'fecha_programacion':'6760a8e68cef14ecd7f8b6fe',
            # 'foto_evidencia_area': '681144fb0d423e25b42818d2',
            # 'foto_evidencia_area_rondin': '66462b9d7124d1540f962087',
            # 'grupo_de_areas_recorrido': '6645052ef8bc829a5ccafaf5',
            # 'nombre_area':'663e5d44f5b8a7ce8211ed0f',
            # 'nombre_del_recorrido': '6645050d873fc2d733961eba',
            # 'nombre_del_recorrido_en_catalog': '6644fb97e14dcb705407e0ef',
            # 'ubicacion_recorrido': '663e5c57f5b8a7ce8211ed0b',
            # 'fecha_inicio_rondin': '6818ea068a7f3446f1bae3b3',
            # 'fecha_fin_rondin': '6760a8e68cef14ecd7f8b6ff',
            # 'check_status': '681fa6a8d916c74b691e174b',
            # 'grupo_incidencias_check': '681144fb0d423e25b42818d3',
            # 'incidente_open': '6811455664dc22ecae83f75b',
            # 'incidente_comentario': '681145323d9b5fa2e16e35cc',
            # 'incidente_area': '663e5d44f5b8a7ce8211ed0f',
            # 'incidente_location': '663e5c57f5b8a7ce8211ed0b',
            # 'incidente_evidencia': '681145323d9b5fa2e16e35cd',
            # 'incidente_documento': '685063ba36910b2da9952697',
            # 'url_registro_rondin': '6750adb2936622aecd075607',
            # 'bitacora_rondin_incidencias': '686468a637d014b9e0ab5090',
            # 'tipo_de_incidencia': '663973809fa65cafa759eb97'
            }
        # lookup = {
        #  'from': 'form_answer',
        #  'localField': 'pase_id',
        #  'foreignField': '_id',
        #  "pipeline": [
        #         {'$match':{
        #             "deleted_at":{"$exists":False},
        #             "form_id": self.PASE_ENTRADA,
        #             }
        #         },
        #         {'$project':{
        #             "_id":0,
        #             'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
        #             'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
        #             }
        #         },
        #         ],
        #  'as': 'pase',
        # }

        query = [
            {'$match': match_query },
            {'$project': proyect_fields},
            # {'$lookup': lookup},
        ]
        # if not filterDate:
        #     query.append(
        #         {"$limit":1}
        #     )
        if dateFrom:
            query.append(
                {'$sort':{'created_at':-1}},
            )
        else:
            query.append(
                {'$sort':{'created_at':-1}},
            )

        records = self.format_cr(self.cr.aggregate(query))
        # print( simplejson.dumps(records, indent=4))
        # for r in records:
        #     pase = r.pop('pase')
        #     r.pop('pase_id')
        #     if len(pase) > 0 :
        #         pase = pase[0]
        #         r['motivo_visita'] = self.unlist(pase.get('motivo_visita',''))
        #         r['grupo_areas_acceso'] = self._labels_list(pase.get('grupo_areas_acceso',[]), self.mf)
        #     r['id_gafet'] = r.get('id_gafet','')
        #     r['status_visita'] = r.get('status_visita','').title().replace('_', ' ')
        #     r['contratista'] = self.unlist(r.get('contratista',[]))
        #     r['status_gafete'] = r.get('status_gafete','').title().replace('_', ' ')
        #     r['documento'] = r.get('documento','')
        #     r['grupo_areas_acceso'] = self._labels_list(r.pop('grupo_areas_acceso',[]), self.mf)
        #     r['comentarios'] = self.format_comentarios(r.get('comentarios',[]))
        #     r['vehiculos'] = self.format_vehiculos(r.get('vehiculos',[]))
        #     r['equipos'] = self.format_equipos(r.get('equipos',[]))
        #     r['visita_a'] = self.format_visita(r.get('visita_a',[]))
        print("rondines", simplejson.dumps( records,indent=4))
        return  records

    def bitacora_desglose(self, desglose=''):
        """Grupo y etapas que abren la bitácora en una fila por vehículo/equipo.
        Lo comparten la lista y los conteos del buscador para que cuadren."""
        grupo = {'vehiculos': self.mf['grupo_vehiculos'], 'equipos': self.mf['grupo_equipos']}.get(desglose)
        if not grupo:
            return None, []
        stages = [{'$unwind': {'path': f"$answers.{grupo}", 'includeArrayIndex': 'item_index'}}]
        if desglose == 'vehiculos':
            # Vehículos sin tipo son renglones vacíos del grupo; el front ya los omitía.
            stages.append({'$match': {
                f"answers.{grupo}.{self.TIPO_DE_VEHICULO_OBJ_ID}.{self.mf['tipo_vehiculo']}": {"$nin": ["", None]}
            }})
        return grupo, stages

    def bitacora_search_fields(self, desglose=''):
        pase = f"answers.{self.PASE_ENTRADA_OBJ_ID}"
        status = f"answers.{self.mf['tipo_registro']}"
        # Llaves = las del panel de filtros (filters.py, option in_and_out).
        fields = {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'nombre_visitante': {'label': 'Visitante', 'paths': [f"{pase}.{self.mf['nombre_visita']}"]},
            'contratista': {'label': 'Empresa', 'paths': [f"{pase}.{self.mf['empresa']}"]},
            'status': {
                'label': 'Estatus',
                'paths': [status],
                'options': lambda: self.facet_distinct_options(self.BITACORA_ACCESOS, status),
            },
            'perfil_visita': {'label': 'Perfil', 'paths': [f"{pase}.{self.mf['nombre_perfil']}"]},
            'visita_a': {'label': 'Visita a', 'paths': [
                f"answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}"]},
            'caseta': {'label': 'Caseta', 'paths': [f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area']}"]},
        }
        if desglose == 'vehiculos':
            grupo = f"answers.{self.mf['grupo_vehiculos']}"
            catalogo = f"{grupo}.{self.TIPO_DE_VEHICULO_OBJ_ID}"
            fields.update({
                'placas': {'label': 'Placas', 'paths': [f"{grupo}.{self.mf['placas_vehiculo']}"]},
                'marca_vehiculo': {'label': 'Marca', 'paths': [f"{catalogo}.{self.mf['marca_vehiculo']}"]},
                'tipo_vehiculo': {'label': 'Tipo de vehículo', 'paths': [f"{catalogo}.{self.mf['tipo_vehiculo']}"]},
            })
        return fields

    def get_search_fields_bitacora(self, desglose=''):
        return self.search_fields_config(self.bitacora_search_fields(desglose))

    def get_search_counts_bitacora(self, location=None, area=None, dateFrom='', dateTo='', filterDate="", facets=[], candidates=[], desglose=''):
        # desglose: igual que en get_list_bitacora, cuenta por vehículo/equipo y no por visita.
        # Los filtros del panel llegan como facets exactos (no como dynamic_filters).
        base_match = self.bitacora_base_match(location, area, dateFrom=dateFrom, dateTo=dateTo, filterDate=filterDate)
        stages = self.bitacora_desglose(desglose)[1]
        return self.count_facet_candidates(base_match, self.bitacora_search_fields(desglose), facets, candidates, stages)

    def bitacora_base_match(self, location=None, area=None, prioridades=[], dateFrom='', dateTo='', filterDate="", dynamic_filters={}):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_ACCESOS
        }

        if location:
            if isinstance(location, list):
                match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": {"$in": location}})
            else:
                match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}":location})
        if area:
            match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area']}":area})
        if prioridades:
            match_query[f"answers.{self.bitacora_fields['status_visita']}"] = {"$in": prioridades}
        if dynamic_filters:
            for item in dynamic_filters:
                if item.get('key') == 'status':
                    match_query[f"answers.{self.mf['tipo_registro']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'perfil_visita':
                    match_query[f"answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_perfil']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'visita_a':
                    match_query[f"answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'ubicacion':
                    match_query.update({f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}": {"$in": item.get('value')}})
                else:
                    continue

        zona = self.user.get('timezone','America/Monterrey')
        # En Salidas la fecha que importa es la de salida: quien entró ayer y salió hoy
        # debe aparecer en las salidas de hoy.
        status_filtro = match_query.get(f"answers.{self.mf['tipo_registro']}", {}).get('$in', [])
        campo_fecha = 'fecha_salida' if status_filtro == ['salida'] else 'fecha_entrada'
        return self.facet_date_match(match_query, f"answers.{self.mf[campo_fecha]}", dateFrom, dateTo, filterDate, zona=zona)

    def get_list_bitacora(self, location=None, area=None, prioridades=[], dateFrom='', dateTo='', filterDate="", dynamic_filters={}, limit=20, offset=0, facets=[], desglose=''):
        # desglose='vehiculos' | 'equipos': una fila por vehiculo/equipo (pestañas de
        # Bitácoras), con total y paginación sobre esas filas. Vacío = una por bitácora.
        #---limit/offset deben ser enteros (no texto ni bool) antes de llegar a $skip/$limit
        if not (type(limit) is int and limit > 0 and type(offset) is int and offset >= 0):
            self.LKFException({
                'title': 'Paginación inválida',
                'msg': 'limit debe ser un entero mayor a 0 y offset un entero mayor o igual a 0.',
                'status_code': 400,
            })
        match_query = self.bitacora_base_match(location, area, prioridades, dateFrom, dateTo, filterDate, dynamic_filters)
        facet_conditions = self.build_facets_match(self.bitacora_search_fields(desglose), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions

        grupo, desglose_stages = self.bitacora_desglose(desglose)
        if grupo:
            match_query[f"answers.{grupo}.0"] = {"$exists": True}
            if facet_conditions:
                # Otra vez tras el $unwind: de una visita con varios vehículos solo
                # deben quedar los que cumplen (ej. la placa buscada).
                desglose_stages.append({'$match': {'$and': facet_conditions}})

        proyect_fields ={
            '_id': 1,
            'folio': "$folio",
            'created_at': "$created_at",
            'created_by': "$user_name",
            'updated_at': "$updated_at",
            'a_quien_visita':f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}",
            'documento': f"$answers.{self.mf['documento']}",
            'caseta_entrada':f"$answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['nombre_area']}",
            'codigo_qr':f"$answers.{self.mf['codigo_qr']}",
            'comentarios':f"$answers.{self.bitacora_fields['grupo_comentario']}",
            'fecha_salida':f"$answers.{self.mf['fecha_salida']}",
            'fecha_entrada':f"$answers.{self.mf['fecha_entrada']}",
            'fotografia': f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['foto']}",
            'equipos':f"$answers.{self.mf['grupo_equipos']}",
            'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
            'id_gafet': f"$answers.{self.GAFETES_CAT_OBJ_ID}.{self.gafetes_fields['gafete_id']}",
            'id_locker': f"$answers.{self.LOCKERS_CAT_OBJ_ID}.{self.lockers_fields['locker_id']}",
            'identificacion':  f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['identificacion']}",
            'pase_id': {"$toObjectId":f"$answers.{self.mf['codigo_qr']}"},
            'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
            'nombre_area_salida':f"$answers.{self.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID}.{self.mf['nombre_area_salida']}",
            'nombre_visitante':f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_visita']}",
            'contratista':f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['empresa']}",
            'perfil_visita':{'$arrayElemAt': [f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.mf['nombre_perfil']}",0]},
            'status_gafete':f"$answers.{self.mf['status_gafete']}",
            'status_visita':f"$answers.{self.mf['tipo_registro']}",
            'ubicacion':f"$answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}",
            'vehiculos':f"$answers.{self.mf['grupo_vehiculos']}",
            'visita_a': f"$answers.{self.mf['grupo_visitados']}"
        }
        if grupo:
            # Tras el $unwind el grupo es un objeto; se envuelve en lista para format_vehiculos/equipos.
            proyect_fields[desglose] = [f"$answers.{grupo}"]
            proyect_fields['item_index'] = 1

        lookup = {
            'from': 'form_answer',
            'localField': 'pase_id',
            'foreignField': '_id',
            "pipeline": [
                {'$match':{
                    "deleted_at":{"$exists":False},
                    "form_id": self.PASE_ENTRADA,
                }},
                {'$project':{
                    "_id": 0,
                    'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
                    'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
                }},
            ],
            'as': 'pase',
        }

        query = [
            {'$match': match_query },
            *desglose_stages,
            {'$project': proyect_fields},
            {'$lookup': lookup},
            {'$sort': {'created_at': -1, '_id': -1, 'item_index': 1} if grupo else {'created_at':-1}},
        ]

        count_query = [
            {"$match": match_query},
            *desglose_stages,
            {"$count": "total"}
        ]

        count_result = self.format_cr(self.cr.aggregate(count_query))
        total_count = count_result[0]['total'] if count_result else 0
        current_page = (offset // limit) + 1 if limit else 1
        total_pages = ceil(total_count / limit) if limit else 1

        query.append({'$skip': offset})
        query.append({'$limit': limit})

        records = self.format_cr(self.cr.aggregate(query))

        for r in records:
            pase = r.pop('pase')
            pase_id = r.pop('pase_id')
            if len(pase) > 0 :
                pase = pase[0]
                r['motivo_visita'] = self.unlist(pase.get('motivo_visita',''))
                r['grupo_areas_acceso'] = self._labels_list(pase.get('grupo_areas_acceso',[]), self.mf)
            r['id_gafet'] = r.get('id_gafet','')
            r['status_visita'] = r.get('status_visita','').title().replace('_', ' ')
            r['contratista'] = self.unlist(r.get('contratista',[]))
            r['status_gafete'] = r.get('status_gafete','').title().replace('_', ' ')
            r['documento'] = r.get('documento','')
            r['grupo_areas_acceso'] = self._labels_list(r.pop('grupo_areas_acceso',[]), self.mf)
            r['comentarios'] = self.format_comentarios(r.get('comentarios',[]))
            r['vehiculos'] = self.format_vehiculos(r.get('vehiculos',[]))
            r['equipos'] = self.format_equipos(r.get('equipos',[]))
            r['visita_a'] = self.format_visita(r.get('visita_a',[]))
            r['pase_id']=str(pase_id)
            r['created_by'] = r.get('created_by','')

        return {
            "records": records,
            "total_records": total_count,
            "total_pages": total_pages,
            "actual_page": current_page,
            "records_on_page": len(records)
        }

    def procesar_devoluciones_item(self, item):
        # Extraemos las listas para trabajar más fácilmente
        equipos = item.get('grupo_equipos', [])
        devoluciones_totales = item.get('grupo_equipos_devolucion', [])

        for equipo in equipos:
            # Foto y comentario del prestamo. Los registros viejos los tienen guardados
            # con los ids de Devoluciones (evidencia_entrega/comentario_entrega) dentro del equipo.
            equipo['evidencia_prestamo'] = equipo.get('evidencia_prestamo') or equipo.get('evidencia_entrega') or []
            equipo['comentario_prestamo'] = equipo.get('comentario_prestamo') or equipo.get('comentario_entrega') or ""
            # TODO: alias temporal para la app movil publicada, que aun lee estos nombres
            # del equipo. Quitar cuando salga la version que lee evidencia_prestamo.
            equipo['evidencia_entrega'] = equipo['evidencia_prestamo']
            equipo['comentario_entrega'] = equipo['comentario_prestamo']

            # Obtenemos el ID que identifica el movimiento del equipo
            id_mov = equipo.get('id_movimiento')

            # Filtramos las devoluciones que correspondan a este id_movimiento
            # Usamos una lista porque mencionas que puede haber múltiples devoluciones parciales
            devoluciones_equipo = [
                dev for dev in devoluciones_totales
                if dev.get('id_movimiento_devolucion') == id_mov
            ]

            # Agregamos la nueva llave con la lista de sus devoluciones
            equipo['devoluciones'] = devoluciones_equipo

        return item


    def get_gafetes(self, status='Disponible', location=None, area=None, gafete_id=None, limit=1000, skip=0):
        selector = {}
        if status:
            selector.update({f"answers.{self.mf['status_gafete']}":status})
        if location:
            selector.update({f"answers.{self.f['location']}":location})
        if area:
            selector.update({f"answers.{self.f['area']}":area})
        if gafete_id:
            selector.update({f"answers.{self.gafetes_fields['gafete_id']}":gafete_id})
        if not selector:
            selector = {"_id":{"$gt":None}}
        mango_query = {
            "selector": selector,
            "limit":limit,
            "skip":skip
        }
        data = self.lkf_api.search_catalog( self.GAFETES_CAT_ID, mango_query)
        if data:
            format_data = self.format_gafete(data)
            return format_data
        return []

    def get_lockers(self, status='Disponible', location=None, area=None, tipo_locker='Locker', locker_id=None, limit=1000, skip=0):
        selector = {}
        if status:
            selector.update({f"answers.{self.mf['status_locker']}":status})
        if location:
            selector.update({f"answers.{self.f['location']}":location})
        if area:
            selector.update({f"answers.{self.f['area']}":area})
        if tipo_locker:
            selector.update({f"answers.{self.mf['tipo_locker']}":tipo_locker})
        if locker_id:
            selector.update({f"answers.{self.mf['locker_id']}":locker_id})
        if not selector:
            selector = {"_id":{"$gt":None}}
        mango_query = {
            "selector": selector,
            "limit":limit,
            "skip":skip
        }
        return self.format_lockers(self.lkf_api.search_catalog( self.LOCKERS_CAT_ID, mango_query))

    def fallas_search_fields(self):
        ff = self.fallas_fields
        estatus = f"answers.{ff['falla_estatus']}"
        # Llaves = las del panel de filtros (filters.py, option fallas).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'tipo_falla': {'label': 'Falla', 'paths': [f"answers.{self.LISTA_FALLAS_CAT_OBJ_ID}.{ff['falla']}"]},
            'estatus_falla': {
                'label': 'Estatus',
                'paths': [estatus],
                'options': lambda: self.facet_distinct_options(self.BITACORA_FALLAS, estatus),
            },
            'reportado_por': {'label': 'Reportado por', 'paths': [f"answers.{ff['falla_reporta_catalog']}.{ff['falla_reporta_nombre']}"]},
            'area': {'label': 'Área', 'paths': [f"answers.{ff['falla_ubicacion_catalog']}.{ff['falla_caseta']}"]},
            'falla_comentarios': {'label': 'Comentarios', 'paths': [f"answers.{ff['falla_comentarios']}"]},
        }

    def fallas_base_match(self, location=None, area=None, status=None, folio=None, dateFrom="", dateTo="", filterDate=""):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_FALLAS,
        }
        # El front manda una lista de ubicaciones; otros callers mandan un string.
        locations = location if isinstance(location, list) else [location]
        locations = [loc for loc in locations if loc]
        if locations:
            match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_ubicacion']}"] = {"$in": locations}
        if area:
            match_query[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.fallas_fields['falla_caseta']}"] = area
        if status:
            match_query[f"answers.{self.fallas_fields['falla_estatus']}"] = status
        if folio:
            match_query.update({"folio":folio})
        return self.facet_date_match(match_query, f"answers.{self.fallas_fields['falla_fecha_hora']}", dateFrom, dateTo, filterDate)

    def get_search_fields_fallas(self):
        return self.search_fields_config(self.fallas_search_fields())

    def get_search_counts_fallas(self, location=None, area=None, status=None, dateFrom="", dateTo="", filterDate="", facets=[], candidates=[]):
        base_match = self.fallas_base_match(location, area, status, dateFrom=dateFrom, dateTo=dateTo, filterDate=filterDate)
        return self.count_facet_candidates(base_match, self.fallas_search_fields(), facets, candidates)

    def get_list_fallas(self, location=None, area=None,status=None, folio=None, dateFrom="", dateTo="", filterDate="", limit=None, skip=0, facets=[]):
        match_query = self.fallas_base_match(location, area, status, folio, dateFrom, dateTo, filterDate)
        facet_conditions = self.build_facets_match(self.fallas_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        project = {
                "folio": "$folio",
                'created_at':'$created_at',
                'falla_estatus': f"$answers.{self.fallas_fields['falla_estatus']}",
                'falla_fecha_hora': f"$answers.{self.fallas_fields['falla_fecha_hora']}",
                'falla_reporta_nombre': f"$answers.{self.fallas_fields['falla_reporta_catalog']}.{self.fallas_fields['falla_reporta_nombre']}",
                'falla_reporta_departamento': f"$answers.{self.fallas_fields['falla_reporta_catalog']}.{self.fallas_fields['falla_reporta_departamento']}",
                'falla_ubicacion': f"$answers.{self.fallas_fields['falla_ubicacion_catalog']}.{self.fallas_fields['falla_ubicacion']}",
                'falla_caseta':f"$answers.{self.fallas_fields['falla_ubicacion_catalog']}.{self.fallas_fields['falla_caseta']}",
                'falla':f"$answers.{self.fallas_fields['falla_catalog']}.{self.fallas_fields['falla']}",
                'falla_objeto_afectado':f"$answers.{self.LISTA_FALLAS_CAT_OBJ_ID}.{self.fallas_fields['falla_subconcepto']}",
                'falla_comentarios':f"$answers.{self.fallas_fields['falla_comentarios']}",
                'falla_evidencia': f"$answers.{self.fallas_fields['falla_evidencia']}",
                'falla_documento':f"$answers.{self.fallas_fields['falla_documento']}",
                'falla_responsable_solucionar_nombre':f"$answers.{self.fallas_fields['falla_responsable_solucionar_catalog']}.{self.fallas_fields['falla_responsable_solucionar_nombre']}",
                'falla_responsable_solucionar_documento':f"$answers.{self.fallas_fields['falla_responsable_solucionar_catalog']}.{self.fallas_fields['falla_responsable_solucionar_documento']}",
                'falla_comentario_solucion':f"$answers.{self.fallas_fields['falla_comentario_solucion']}",
                'falla_folio_accion_correctiva':f"$answers.{self.fallas_fields['falla_folio_accion_correctiva']}",
                'falla_evidencia_solucion':f"$answers.{self.fallas_fields['falla_evidencia_solucion']}",
                'falla_documento_solucion':f"$answers.{self.fallas_fields['falla_documento_solucion']}",
                # 'falla_fecha_hora_solucion':f"$answers.{self.fallas_fields['falla_fecha_hora_solucion']}",
                'falla_grupo_seguimiento':f"$answers.{self.fallas_fields['falla_grupo_seguimiento']}",
            }

        def format_falla(r):
            if r:
                r['falla_grupo_seguimiento_formated'] = self.format_seguimiento_fallas(r.get('falla_grupo_seguimiento',[]))
                r.pop('falla_grupo_seguimiento', None)
            return r

        if limit is not None:
            return self.facet_list_page(match_query, project, {'created_at': -1}, limit, skip, format_falla)

        # Formato anterior (lista completa) para quien todavía no pagina:
        # front desplegado, app móvil y get_failure_by_folio.
        query = [
            {'$match': match_query },
            {'$project': project},
            {'$sort':{'created_at':-1}},
        ]
        return [format_falla(r) for r in self.format_cr_result(self.cr.aggregate(query))]


    def incidencias_search_fields(self):
        f = self.incidence_fields
        estatus = f"answers.{f['estatus']}"
        prioridad = f"answers.{f['prioridad_incidencia']}"
        # Llaves = las del panel de filtros (filters.py, option incidencias).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'tipo_incidencia': {'label': 'Incidente', 'paths': [
                f"answers.{f['incidencia_catalog']}.{f['incidencia']}", f"answers.{f['incidencia']}"]},
            'estatus_incidencia': {
                'label': 'Estatus',
                'paths': [estatus],
                'options': lambda: self.facet_distinct_options(self.BITACORA_INCIDENCIAS, estatus),
            },
            'prioridad_incidencia': {
                'label': 'Gravedad',
                'paths': [prioridad],
                'options': lambda: self.facet_distinct_options(
                    self.BITACORA_INCIDENCIAS, prioridad,
                    labels={'critica': 'Crítica'}, order=['leve', 'moderada', 'critica']),
            },
            'reportado_por': {'label': 'Reportado por', 'paths': [f"answers.{f['reporta_incidencia_catalog']}.{f['reporta_incidencia']}"]},
            'area': {'label': 'Lugar del incidente', 'paths': [f"answers.{f['area_incidencia_catalog']}.{f['area_incidencia']}"]},
            'comentario_incidencia': {'label': 'Descripción', 'paths': [f"answers.{f['comentario_incidencia']}"]},
        }

    def incidencias_base_match(self, location=None, area=None, prioridades=[], dateFrom="", dateTo="", filterDate="", folio=None, status=None):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_INCIDENCIAS,
        }
        if location:
             # El front puede mandar una ubicacion (str) o varias (list) desde el selector del header
             ubicacion_key = f"answers.{self.incidence_fields['ubicacion_incidencia_catalog']}.{self.incidence_fields['ubicacion_incidencia']}"
             match_query[ubicacion_key] = {"$in": location} if isinstance(location, list) else location
        if area:
             match_query[f"answers.{self.incidence_fields['area_incidencia_catalog']}.{self.incidence_fields['area_incidencia']}"] = area
        # Prioridad y estatus se guardan normalizados (ej. 'critica', 'abierto'); se acepta
        # cualquier capitalización/acento del caller.
        prioridades = [self.clean_text(p) for p in (prioridades or []) if p]
        if prioridades:
            match_query[f"answers.{self.incidence_fields['prioridad_incidencia']}"] = {"$in": prioridades}
        if folio:
            match_query.update({"folio":folio})
        if status:
            match_query.update({f"answers.{self.incidence_fields['estatus']}": self.clean_text(status)})

        return self.facet_date_match(match_query, f"answers.{self.incidence_fields['fecha_hora_incidencia']}", dateFrom, dateTo, filterDate)

    def get_search_fields_incidencias(self):
        return self.search_fields_config(self.incidencias_search_fields())

    def get_search_counts_incidencias(self, location=None, area=None, dateFrom="", dateTo="", filterDate="", status=None, facets=[], candidates=[]):
        base_match = self.incidencias_base_match(location, area, dateFrom=dateFrom, dateTo=dateTo, filterDate=filterDate, status=status)
        return self.count_facet_candidates(base_match, self.incidencias_search_fields(), facets, candidates)

    def get_list_incidences(self, location, area, prioridades=[], dateFrom="", dateTo="", filterDate="", folio=None, status=None, limit=None, skip=0, facets=[]):
        match_query = self.incidencias_base_match(location, area, prioridades, dateFrom, dateTo, filterDate, folio, status)
        facet_conditions = self.build_facets_match(self.incidencias_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        project = {
                'folio': '$folio',
                'created_at': '$created_at',
                'reporta_incidencia': f"$answers.{self.incidence_fields['reporta_incidencia_catalog']}.{self.incidence_fields['reporta_incidencia']}",
                'fecha_hora_incidencia':f"$answers.{self.incidence_fields['fecha_hora_incidencia']}",
                'ubicacion_incidencia': f"$answers.{self.incidence_fields['ubicacion_incidencia_catalog']}.{self.incidence_fields['ubicacion_incidencia']}",
                'area_incidencia': f"$answers.{self.incidence_fields['area_incidencia_catalog']}.{self.incidence_fields['area_incidencia']}",
                'incidencia': f"$answers.{self.incidence_fields['incidencia_catalog']}.{self.incidence_fields['incidencia']}",
                'tipo_incidencia': f"$answers.{self.incidence_fields['tipo_incidencia']}",
                'comentario_incidencia': f"$answers.{self.incidence_fields['comentario_incidencia']}",
                'tipo_dano_incidencia': f"$answers.{self.incidence_fields['tipo_dano_incidencia']}",
                'dano_incidencia':f"$answers.{self.incidence_fields['dano_incidencia']}",

                'evidencia_incidencia':f"$answers.{self.incidence_fields['evidencia_incidencia']}",
                'documento_incidencia':f"$answers.{self.incidence_fields['documento_incidencia']}",
                'prioridad_incidencia':f"$answers.{self.incidence_fields['prioridad_incidencia']}",
                'origen_incidencia':f"$answers.{self.incidence_fields['origen_incidencia']}",
                'url_registro_padre':f"$answers.{self.incidence_fields['url_registro_padre']}",
                'notificacion_incidencia':f"$answers.{self.incidence_fields['notificacion_incidencia']}",
                'total_deposito_incidencia':f"$answers.{self.incidence_fields['total_deposito_incidencia']}",
                'datos_deposito_incidencia':f"$answers.{self.incidence_fields['datos_deposito_incidencia']}",

                'tags':f"$answers.{self.incidence_fields['tags']}",

                'estatus':f"$answers.{self.incidence_fields['estatus']}",

                'nombre_completo_persona_extraviada':f"$answers.{self.incidence_fields['nombre_completo_persona_extraviada']}",
                'edad':f"$answers.{self.incidence_fields['edad']}",
                'color_piel':f"$answers.{self.incidence_fields['color_piel']}",
                'color_cabello': f"$answers.{self.incidence_fields['color_cabello']}",
                'estatura_aproximada':f"$answers.{self.incidence_fields['estatura_aproximada']}",
                'descripcion_fisica_vestimenta':f"$answers.{self.incidence_fields['descripcion_fisica_vestimenta']}",
                'nombre_completo_responsable': f"$answers.{self.incidence_fields['nombre_completo_responsable']}",
                'parentesco': f"$answers.{self.incidence_fields['parentesco']}",
                'num_doc_identidad': f"$answers.{self.incidence_fields['num_doc_identidad']}",
                'telefono': f"$answers.{self.incidence_fields['telefono']}",
                'info_coincide_con_videos': f"$answers.{self.incidence_fields['info_coincide_con_videos']}",
                'responsable_que_entrega': f"$answers.{self.incidence_fields['responsable_que_entrega']}",
                #'responsable_que_recibe':f"$answers.{self.incidence_fields['responsable_que_recibe']}",

                #Robo de cableado
                'valor_estimado': f"$answers.{self.incidence_fields['valor_estimado']}",
                'pertenencias_sustraidas': f"$answers.{self.incidence_fields['pertenencias_sustraidas']}",
                #Robo de vehiculo
                'placas': f"$answers.{self.incidence_fields['placas']}",
                'tipo': f"$answers.{self.incidence_fields['tipo']}",
                'marca':f"$answers.{self.incidence_fields['marca']}",
                'modelo':f"$answers.{self.incidence_fields['modelo']}",
                'color': f"$answers.{self.incidence_fields['color']}",

                'categoria':f"$answers.{self.incidence_fields['incidencia_catalog']}.{self.incidence_fields['categoria']}",
                'sub_categoria':f"$answers.{self.incidence_fields['incidencia_catalog']}.{self.incidence_fields['sub_categoria']}",
                'incidencia':f"$answers.{self.incidence_fields['incidencia_catalog']}.{self.incidence_fields['incidencia']}",

                #Grupos repetitivos
                'personas_involucradas_incidencia':f"$answers.{self.incidence_fields['personas_involucradas_incidencia']}",
                'afectacion_patrimonial_incidencia':f"$answers.{self.incidence_fields['afectacion_patrimonial_incidencia']}",
                'acciones_tomadas_incidencia':f"$answers.{self.incidence_fields['acciones_tomadas_incidencia']}",
                'seguimientos_incidencia':f"$answers.{self.incidence_fields['seguimientos_incidencia']}",
        }

        def format_incidencia(r):
            r['personas_involucradas_incidencia'] = self.format_personas_involucradas(r.get('personas_involucradas_incidencia',[]))
            r['acciones_tomadas_incidencia'] = self.format_acciones(r.get('acciones_tomadas_incidencia',[]))
            r['afectacion_patrimonial_incidencia'] = self.format_afectacion_patrimonial(r.get('afectacion_patrimonial_incidencia',[]))
            r['datos_deposito_incidencia'] = self.format_datos_deposito(r.get('datos_deposito_incidencia',[]))
            r['seguimientos_incidencia'] = self.format_seguimiento_incidencias(r.get('seguimientos_incidencia',[]))
            r['tags'] = self.format_tags_incidencias(r.get('tags',[]))
            r['prioridad_incidencia'] = r.get('prioridad_incidencia',[]).title()
            r['color_piel'] = r.get('color_piel',"").capitalize().replace("_", " ")
            r['estatus'] = r.get('estatus',"").capitalize()
            return r

        if limit is not None:
            page = self.facet_list_page(match_query, project, {'created_at': -1}, limit, skip)
            page['records'] = [format_incidencia(r) for r in self.format_cr(page['records'])]
            return page

        # Formato anterior (lista completa) para quien todavía no pagina.
        query = [
            {'$match': match_query },
            {'$project': project},
            {'$sort':{'created_at':-1}}
        ]
        result = self.format_cr_result(self.cr.aggregate(query))
        return [format_incidencia(r) for r in self.format_cr(result)]

    def notas_search_fields(self):
        nf = self.notes_fields
        estatus = f"answers.{nf['note_status']}"
        # Llaves = las del panel de filtros (filters.py, option notas; "creador_por" tal cual).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'note': {'label': 'Nota', 'paths': [f"answers.{nf['note']}"]},
            'estatus': {
                'label': 'Estatus',
                'paths': [estatus],
                'options': lambda: self.facet_distinct_options(self.ACCESOS_NOTAS, estatus),
            },
            'creador_por': {'label': 'Creado por', 'paths': ['created_by_name']},
            'note_guard': {'label': 'Guardia', 'paths': [f"answers.{nf['note_catalog_guard']}.{nf['note_guard']}"]},
            'note_booth': {'label': 'Caseta', 'paths': [f"answers.{nf['note_catalog_booth']}.{nf['note_booth']}"]},
        }

    def notas_base_match(self, location=None, area=None, status=None, dateFrom="", dateTo="", filterDate="", locations=[]):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.ACCESOS_NOTAS,
        }
        ubicacion = f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}"
        if locations:
            match_query[ubicacion] = {"$in": locations}
        elif isinstance(location, list):
            match_query[ubicacion] = {"$in": location}
        else:
            # Comportamiento de siempre: una ubicación (también vacía) por igualdad.
            match_query[ubicacion] = location
        if area and not area == 'todas':
            match_query.update({
                f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['area']}":area
            })
        # status "dia" (desde turnos) = sin filtro de estatus; "" = sin filtro (buscador nuevo).
        if status and status != 'dia':
            match_query.update({f"answers.{self.notes_fields['note_status']}":status})
        if filterDate:
            return self.facet_date_match(match_query, f"answers.{self.notes_fields['note_open_date']}", dateFrom, dateTo, filterDate)
        if dateFrom and dateTo:
            if dateFrom == dateTo:
                if "T" not in dateFrom:
                    dateFrom += " 00:00:00"
                    dateTo += " 23:59:59"
            else:
                if "T" not in dateFrom:
                    dateFrom += " 00:00:00"
                if "T" not in dateTo:
                    dateTo += " 23:59:59"

            match_query.update({
                f"answers.{self.notes_fields['note_open_date']}": {"$gte": dateFrom, "$lte": dateTo}
            })
        elif dateFrom:
            if "T" not in dateFrom:
                dateFrom += " 00:00:00"
            match_query.update({
                f"answers.{self.notes_fields['note_open_date']}": {"$gte": dateFrom}
            })
        elif dateTo:
            if "T" not in dateTo:
                dateTo += " 23:59:59"
            match_query.update({
                f"answers.{self.notes_fields['note_open_date']}": {"$lte": dateTo}
            })
        return match_query

    def get_search_fields_notas(self):
        return self.search_fields_config(self.notas_search_fields())

    def get_search_counts_notas(self, location=None, area=None, status=None, dateFrom="", dateTo="", filterDate="", locations=[], facets=[], candidates=[]):
        base_match = self.notas_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        return self.count_facet_candidates(base_match, self.notas_search_fields(), facets, candidates)

    def get_list_notes(self, location, area, status=None, limit=10, offset=0, dateFrom="", dateTo="", filterDate="", locations=[], facets=[]):
        '''
        Función para obtener las notas, puedes pasarle un area, una ubicacion, un estatus, una fecha desde
        y una fecha hasta
        '''
        match_query = self.notas_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        facet_conditions = self.build_facets_match(self.notas_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        query = [
            {'$match': match_query },
            {'$project': {
                "folio":"$folio",
                "created_at": 1,
                "created_by_name": f"$created_by_name",
                "created_by_id": f"$created_by_id",
                "created_by_email": f"$created_by_email",
                "note_status": f"$answers.{self.notes_fields['note_status']}",
                "note_open_date": f"$answers.{self.notes_fields['note_open_date']}",
                "note_close_date": f"$answers.{self.notes_fields['note_close_date']}",
                "note_booth": f"$answers.{self.notes_fields['note_catalog_booth']}.{self.notes_fields['note_booth']}",
                "note_guard": f"$answers.{self.notes_fields['note_catalog_guard']}.{self.notes_fields['note_guard']}",
                "note_guard_close": f"$answers.{self.notes_fields['note_catalog_guard_close']}.{self.notes_fields['note_guard_close']}",
                "note": f"$answers.{self.notes_fields['note']}",
                "note_file": f"$answers.{self.notes_fields['note_file']}",
                "note_pic": f"$answers.{self.notes_fields['note_pic']}",
                "note_comments": f"$answers.{self.notes_fields['note_comments_group']}",
            }},
            {'$sort':{'created_at':-1}},
        ]

        query.append({'$skip': offset})
        query.append({'$limit': limit})

        records = self.format_cr(self.cr.aggregate(query))

        count_query = [
            {'$match': match_query},
            {'$count': 'total'}
        ]

        count_result = self.format_cr(self.cr.aggregate(count_query))
        total_count = count_result[0]['total'] if count_result else 0
        total_pages = ceil(total_count / limit) if limit else 1
        current_page = (offset // limit) + 1 if limit else 1

        notes = {
            'records': records,
            'total_records': total_count,
            'total_pages': total_pages,
            'actual_page': current_page
        }

        return notes

    def get_lista_pase(self, location, status='activo', inActive="true", area=None):
        status_value = self.pase_entrada_fields.get('status_pase', '')
        # Con caseta multiubicación se listan los pases de cualquiera de sus ubicaciones.
        locations = self.get_booth_locations(area, location)
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.PASE_ENTRADA,
        }

        if inActive == "true":
            match_query[f"answers.{self.pase_entrada_fields['status_pase']}"] = {"$ne": "activo"}
        elif status == 'activo':
            #---"por autorizar" cuenta como activo (do_access lo deja entrar), asi
            #   que tambien sale en la lista de pases activos de la caseta.
            match_query[f"answers.{self.pase_entrada_fields['status_pase']}"] = {"$in": ['activo', 'por_autorizar']}
        else:
            match_query[f"answers.{self.pase_entrada_fields['status_pase']}"] = status

        proyect_fields = {
            '_id': 1,
            'folio': f"$folio",
            'ubicacion': f"$answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
            # Si no viene ni el nombre de la visita autorizada ni el del walkin,
            # regresamos "Sin Nombre" en vez de null/vacío.
            'nombre': {
                "$ifNull": [
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['nombre_visita']}",
                    {
                        "$ifNull": [
                            f"$answers.{self.mf['nombre_pase']}",
                            "Sin Nombre",
                        ]
                    },
                ]
            },
            'estatus': f"$answers.{self.pase_entrada_fields['status_pase']}",
            'empresa': {
                "$ifNull": [
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}",
                    f"$answers.{self.pase_entrada_fields['walkin_empresa']}",
                ]
            },
            'foto': {
                "$ifNull": [
                    f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['foto']}",
                    f"$answers.{self.pase_entrada_fields['walkin_fotografia']}",
                ]
            },
            # Link/URL al pase padre si este pase es un pase hijo (acompañante).
            # Ajusta la key 'url_padre' si en pase_entrada_fields vive con otro nombre.
            'url_padre': {"$ifNull": [f"$answers.{self.pase_entrada_fields['url_padre']}", ""]},
            # Bandera booleana de conveniencia: True si el pase tiene url_padre no vacío.
            'tiene_padre': {
                "$and": [
                    {"$ne": [{"$ifNull": [f"$answers.{self.pase_entrada_fields['url_padre']}", ""]}, None]},
                    {"$ne": [{"$ifNull": [f"$answers.{self.pase_entrada_fields['url_padre']}", ""]}, ""]},
                ]
            },
        }

        query = [
            {'$match': match_query},
            # Sin $unwind: un pase con varias de las ubicaciones saldría repetido.
            {'$match': {f"answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}": {"$in": locations}}},
            {'$project': proyect_fields},
            {'$sort': {'_id': -1}},
        ]

        records = self.format_cr(self.cr.aggregate(query))
        for rec in records:
            # 'ubicacion' sigue siendo un string: la ubicación de la caseta que coincide con el pase.
            ubicaciones_pase = rec.get('ubicacion') or []
            ubicaciones_pase = ubicaciones_pase if isinstance(ubicaciones_pase, list) else [ubicaciones_pase]
            rec['ubicacion'] = next((loc for loc in locations if loc in ubicaciones_pase), self.unlist(ubicaciones_pase))
            rec['qr_code'] = rec['_id']
            rec['empresa'] = self.unlist(rec.get('empresa', []))
        return records

    def get_list_last_user_move(self, qr, limit=100, status=False):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.BITACORA_ACCESOS,
            f"answers.{self.mf['codigo_qr']}":qr,
        }

        if status == 'in':
            status = 'entrada'
        elif status == 'out':
            status = 'salida'
        elif status == 'deny':
            status = 'acceso_denegado'
        if status:
            match_query.update({
                f"answers.{self.bitacora_fields['status_visita']}": status
                })
        res = self.cr.find(
            match_query,
            {
                'pase_status': f"$answers.{self.PASE_ENTRADA_OBJ_ID}.{self.pase_entrada_fields['status_pase']}",
                'comentarios': f"$answers.{self.bitacora_fields['grupo_comentario']}",
                'checkin_date': f"$answers.{self.bitacora_fields['fecha_entrada']}",
                'checkout_date': f"$answers.{self.bitacora_fields['fecha_salida']}",
                'duration':f"$answers.{self.mf['duracion']}",
                'equipos':f"$answers.{self.mf['grupo_equipos']}",
                'equipos':f"$answers.{self.mf['grupo_equipos']}",
                'folio':'$folio',
                'fecha':f"$answers.{self.mf['fecha_entrada']}",
                'status_visita': f"$answers.{self.bitacora_fields['status_visita']}",
                'gafete_id': f"$answers.{self.GAFETES_CAT_OBJ_ID}.{self.gafetes_fields['gafete_id']}",
                'locker_id': f"$answers.{self.LOCKERS_CAT_OBJ_ID}.{self.mf['locker_id']}",
                'visita_a':f"$answers.{self.bitacora_fields['visita_a']}",
                #Vehiculos
                'vehiculos':f"$answers.{self.mf['grupo_vehiculos']}",
            }
            ).sort('updated_at', -1).limit(limit)

        result = self.format_cr(res)
        for r in result:
            r['vehiculos'] = self.format_vehiculos(r.get('vehiculos',[]))
            # r['equipos'] = self.format_equipos(r.get('equipos',[]))
            r['comentarios'] = self.format_comentarios(r.get('comentarios',[]))
            r['visita_a']= self.format_visita(r.get('visita_a',[]))
            # r['status_pase'] = r.get(self.pase_entrada_fields['status_pase'],'')
            # if r.get('comentario'):
            #     coment=[]
            #     for c in r['comentario']:
            #         row = {
            #             'comentario':c.get(self.bitacora_fields['comentario']),
            #             'tipo_comentario':c.get(self.bitacora_fields['tipo_comentario'])
            #         }
            #     coment.append(row)
            #     r['comentario'] = coment
            equipos = r.get('equipos', [])
            if equipos:  # Verifica si la lista de equipos no está vacía
                r['equipos'] = self.format_equipos(equipos)
            else:
                r['equipos'] = []  # O alguna otra lógica que desees aplicar si está vacía
                match_query2 = {
                    "deleted_at":{"$exists":False},
                    "form_id": self.PASE_ENTRADA,
                    f"answers.{self.mf['codigo_qr']}":qr,
                }
                res2= self.cr.find(
                match_query2,
                {
                    'equipos':f"$answers.{self.mf['grupo_equipos']}",
                }).sort('updated_at', -1).limit(limit)
                result2 = self.format_cr(res2)
                for r2 in result2:
                    r['equipos'] = self.format_equipos(r2.get('equipos',[]))
        return result

    def get_pefiles_walkin(self, location):
        query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CONF_PERFILES,
            f"answers.{self.PERFILES_OBJ_ID}.{self.mf['walkin']}":'Si'
        }
        format_filed = {
            'perfil': f"$answers.{self.PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}",
            'ubicacion': f"$answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}"
            }
        res = []
        for r in self.cr.find(query,format_filed):
            if r.get('perfil'):
                if location:
                    if r.get('ubicacion'):
                        if r['ubicacion'] == location:
                            if r['perfil'] not in res:
                                res.append(r['perfil'])
                    else:
                        if r['perfil'] not in res:
                            res.append(r['perfil'])
                else:
                    if r['perfil'] not in res:
                        res.append(r['perfil'])
        return res

    def get_proveedores_paqueteria(self):
        """
        Obtiene los proveedores de paquetería de la FORMA de PROVEEDORES.
        """
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.PROVEEDORES_FORM,
                f"answers.{self.f['tipo_de_proveedor']}": "paqueteria"
            }},
            {"$project": {
                "_id": 0,
                "nombre_proveedor": f"$answers.{self.f['nombre_comercial']}"
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = []
        if data:
            format_data = {i.get('nombre_proveedor') for i in data}
            format_data = list(format_data)
        return format_data

    def _hidratar_acompanantes(self, records_con_grupo):
        """
        records_con_grupo: lista de dicts, cada uno con la key 'acompanantes_grupo' cruda.
        Modifica cada record in-place, normalizando y agregando el estatus real de cada acompañante.
        """
        pase_fields_inv = {v: k for k, v in self.pase_entrada_fields.items()}
        all_qr_codes = set()

        for x in records_con_grupo:
            grupo_visita = x.get('acompanantes_grupo') or []
            acompanantes = []
            for acompanante in grupo_visita:
                item = {pase_fields_inv.get(k, k): v for k, v in acompanante.items()}
                url = item.get('url_hijo', '')
                if url:
                    item['qr_code'] = url.rstrip('/').rsplit('/', 1)[-1]
                    if ObjectId.is_valid(item['qr_code']):
                        all_qr_codes.add(item['qr_code'])
                acompanantes.append(item)
            x['acompanantes_grupo'] = acompanantes

        if not all_qr_codes:
            return

        extra_fields = [
            'status_pase', 'walkin_fotografia', 'walkin_identificacion', 'link',
            'walkin_nombre', 'walkin_email', 'walkin_telefono',
        ]
        field_aliases = {
            'status_pase': 'estatus',
            'walkin_fotografia': 'foto',
            'walkin_identificacion': 'identificacion',
            'link': 'link',
            'walkin_nombre': 'nombre_acompanante',
            'walkin_email': 'email_acompanante',
            'walkin_telefono': 'telefono_acompanante',
        }
        projection = {f"answers.{self.pase_entrada_fields[f]}": 1 for f in extra_fields}
        pases_info = {
            str(p['_id']): {
                field_aliases[field]: p.get('answers', {}).get(self.pase_entrada_fields[field], '')
                for field in extra_fields
            }
            for p in self.cr.find(
                {'_id': {'$in': [ObjectId(qr) for qr in all_qr_codes]}, 'deleted_at': {'$exists': False}},
                projection,
            )
        }

        for x in records_con_grupo:
            for acompanante in x.get('acompanantes_grupo', []):
                qr = acompanante.get('qr_code', '')
                if qr in pases_info:
                    acompanante.update(pases_info[qr])

    def pases_search_fields(self):
        status = f"answers.{self.pase_entrada_fields['status_pase']}"
        visita = f"answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}"
        # Llaves = las del panel de filtros (filters.py, option pases).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'nombre': {'label': 'Visitante', 'paths': [
                f"{visita}.{self.mf['nombre_visita']}", f"answers.{self.mf['nombre_pase']}"]},
            'empresa': {'label': 'Empresa', 'paths': [
                f"{visita}.{self.mf['empresa']}", f"answers.{self.mf['empresa_pase']}"]},
            'email': {'label': 'Email', 'paths': [
                f"{visita}.{self.mf['email_vista']}", f"answers.{self.mf['email_pase']}"]},
            'status': {
                'label': 'Estatus',
                'paths': [status],
                'options': lambda: self.facet_distinct_options(self.PASE_ENTRADA, status),
            },
            'perfil_visita': {'label': 'Perfil', 'paths': [f"answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}"]},
            'visita_a': {'label': 'Visita a', 'paths': [
                f"answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}"]},
        }

    def get_search_fields_pases(self):
        return self.search_fields_config(self.pases_search_fields())

    def get_search_counts_pases(self, tab_status="", location=None, dateFrom="", dateTo="", filterDate="", locations=[], facets=[], candidates=[]):
        base_match = self.pases_base_match(tab_status=tab_status, location=location, dateFrom=dateFrom, dateTo=dateTo, filterDate=filterDate, locations=locations)
        user_ids = self.get_visible_user_ids()
        if user_ids:
            base_match = self.match_update(base_match, created_by_id=user_ids)
        return self.count_facet_candidates(base_match, self.pases_search_fields(), facets, candidates)

    def pases_base_match(self, tab_status="", search_name=None, location=None, dynamic_filters=[], dateFrom="", dateTo="", filterDate="", locations=[]):
        """Filtro de "mis pases" (visita_a = yo o creado por mí) + pestaña,
        búsqueda, ubicación, filtros del panel y fecha. Sin facets."""
        employee = self.get_employee_data(user_id=self.user.get('user_id'), get_one=True)
        fecha_hoy = datetime.now(pytz.timezone(self.user['timezone'])).replace(microsecond=0).astimezone(pytz.utc).replace(tzinfo=None)
        fecha_local = datetime.now(pytz.timezone(self.user['timezone'])).replace(microsecond=0)
        fecha_utc = fecha_local.astimezone(pytz.utc).replace(tzinfo=None, microsecond=0)
        fecha_hoy_formateada = fecha_hoy.strftime('%Y-%m-%d %H:%M:%S')
        match_query = {
            'form_id':self.PASE_ENTRADA,
            'deleted_at':{'$exists':False},
                '$or': [
            {
                f"answers.{self.pase_entrada_fields['visita_a']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}": employee.get('worker_name')
            },
            {
                'created_by_id': self.user.get('user_id')
            }
        ]
        }

        if not tab_status:
            tab_status = ""
        if tab_status.strip().lower() == "favoritos":
            match_query.update({f"answers.{self.pase_entrada_fields['favoritos']}":'si'})
        elif tab_status.strip().lower() == "activos":
            match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":'activo'})
        elif tab_status.strip().lower() == "vencidos":
            match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":'vencido'})
        elif tab_status.strip().lower() == "por_autorizar":
            match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":'por_autorizar'})
        elif tab_status.strip().lower() == "en_proceso":
            match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":'proceso'})

        if search_name:
            # La búsqueda se suma al $or de "mis pases" (visita_a = yo o creado por
            # mí) en un $and; si lo reemplazara, se verían pases de otros usuarios.
            pattern = re.escape(search_name.strip())
            match_query["$and"] = [
                {"$or": match_query.pop("$or")},
                {"$or": [
                    {f"answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['nombre_visita']}": {"$regex": pattern, "$options": "i"}},
                    {f"answers.{self.mf['nombre_pase']}": {"$regex": pattern, "$options": "i"}}
                ]},
            ]
        if location:
            match_query[f"answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}"] = location
        if locations:
            match_query[f"answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}"] = {"$in": locations}
        if dynamic_filters:
            for item in dynamic_filters:
                if item.get('key') == 'status':
                    match_query[f"answers.{self.pase_entrada_fields['status_pase']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'perfil_visita':
                    match_query[f"answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['nombre_perfil']}"] = {"$in": item.get('value')}
                elif item.get('key') == 'visita_a':
                    match_query[f"answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}"] = {"$in": item.get('value')}
                else:
                    continue

        zona = self.user.get('timezone','America/Monterrey')
        return self.facet_date_match(match_query, f"answers.{self.mf['fecha_desde_visita']}", dateFrom, dateTo, filterDate, zona=zona)

    def get_my_pases(self, tab_status="", limit=10, skip=0, search_name=None, location=None, dynamic_filters=[], dateFrom="", dateTo="", filterDate="", locations=[], facets=[], **kwargs):
        user_ids = self.get_visible_user_ids()
        match_query = self.pases_base_match(tab_status, search_name, location, dynamic_filters, dateFrom, dateTo, filterDate, locations)
        facet_conditions = self.build_facets_match(self.pases_search_fields(), facets)
        if user_ids:
            match_query = self.match_update(match_query, created_by_id=user_ids)
        if facet_conditions:
            match_query.setdefault("$and", []).extend(facet_conditions)

        project = [
            {'$project':
                {
                    '_id': 1,
                    'folio': "$folio",
                    'favoritos':f"$answers.{self.pase_entrada_fields['favoritos']}",
                    'ubicacion': f"$answers.{self.mf['grupo_ubicaciones_pase']}.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
                    'nombre': {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['nombre_visita']}",
                        f"$answers.{self.mf['nombre_pase']}"]},
                    'estatus': f"$answers.{self.pase_entrada_fields['status_pase']}",
                    'empresa': {"$ifNull":[
                         f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}",
                         f"$answers.{self.mf['empresa_pase']}"]},
                    'email':  {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['email_vista']}",
                        f"$answers.{self.mf['email_pase']}"]},
                    'telefono': {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['telefono']}",
                        f"$answers.{self.mf['telefono_pase']}"]},
                    'fecha_desde_visita': f"$answers.{self.mf['fecha_desde_visita']}",
                    'fecha_desde_hasta':{'$ifNull':[
                        f"$answers.{self.mf['fecha_desde_hasta']}",
                        f"$answers.{self.mf['fecha_desde_visita']}"]
                        },
                    'identificacion': {'$ifNull':[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['identificacion']}",
                        f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"]},
                    'foto': {'$ifNull':[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['foto']}",
                        f"$answers.{self.pase_entrada_fields['walkin_fotografia']}"]},
                    'visita_a_nombre':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}",
                    'visita_a_puesto':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['puesto_empleado']}",
                    'visita_a_departamento':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['departamento_empleado']}",
                    'visita_a_user_id':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['user_id_empleado']}",
                    #---El auto registro guarda el usuario del visitado en id_usuario
                    #   (visita_a_set_format): respaldo cuando user_id_empleado viene vacio.
                    'visita_a_id_usuario':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['id_usuario']}",
                    'visita_a_email':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.f['email']}",
                    'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
                    'tipo_de_pase':f"$answers.{self.pase_entrada_fields['perfil_pase']}",
                    'tema_cita':f"$answers.{self.pase_entrada_fields['tema_cita']}",
                    'descripcion':f"$answers.{self.pase_entrada_fields['descripcion']}",
                    'tipo_visita': f"$answers.{self.pase_entrada_fields['tipo_visita']}",
                    'limite_de_acceso': f"$answers.{self.mf['config_limitar_acceso']}",
                    'config_dia_de_acceso': f"$answers.{self.mf['config_dia_de_acceso']}",
                    'limitado_a_dias':f"$answers.{self.mf['config_dias_acceso']}",
                    'tipo_de_comentario': f"$answers.{self.mf['tipo_de_comentario']}",
                    'tipo_fechas_pase': f"$answers.{self.mf['tipo_visita_pase']}",
                    'enviar_correo_pre_registro': f"$answers.{self.pase_entrada_fields['enviar_correo_pre_registro']}",
                    'enviar_correo': f"$answers.{self.pase_entrada_fields['enviar_correo']}",
                    'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
                    'grupo_equipos': f"$answers.{self.mf['grupo_equipos']}",
                    'grupo_vehiculos': f"$answers.{self.mf['grupo_vehiculos']}",
                    'grupo_instrucciones_pase': f"$answers.{self.mf['grupo_instrucciones_pase']}",
                    'comentario_area_pase':f"$answers.{self.mf['grupo_areas_acceso']}.{self.pase_entrada_fields['commentario_area']}",
                    'archivo_invitacion': f"$answers.{self.mf['archivo_invitacion']}",
                    'codigo_qr': f"$answers.{self.mf['codigo_qr']}",
                    'qr_pase': f"$answers.{self.mf['qr_pase']}",
                    'link':f"$answers.{self.pase_entrada_fields['link']}",
                    'perfil_pase': f"$answers.{self.mf['nombre_perfil']}",
                    'status_pase': f"$answers.{self.pase_entrada_fields['status_pase']}",
                    'pdf_to_img': f"$answers.{self.pase_entrada_fields['pdf_to_img']}",
                    'autorizado_por':f"$answers.{self.pase_entrada_fields['autorizado_por']}",
                    'acompanantes_grupo':f"$answers.{self.pase_entrada_fields['acompanantes_grupo']}",
                    'acompanantes':f"$answers.{self.pase_entrada_fields['acompanantes']}",
                    'habilitar_vehiculo':f"$answers.{self.pase_entrada_fields['habilitar_vehiculo']}",
                    'habilitar_identificacion':f"$answers.{self.pase_entrada_fields['habilitar_identificacion']}",
                    'habilitar_fotografia':f"$answers.{self.pase_entrada_fields['habilitar_fotografia']}",
                    'url_padre':f"$answers.{self.pase_entrada_fields['url_padre']}",
                    'created_by': {'$ifNull': ['$created_by_name', '$user_name']}
                }
            },
        ]
        # Conteo total y pagina en una sola pasada; se ordena y pagina antes del $project
        query = [
            {"$match": match_query},
            {'$sort': {'_id': -1}},
            {'$facet': {
                'total': [{'$count': 'n'}],
                'records': [{'$skip': skip}, {'$limit': limit}] + project,
            }},
        ]
        result = (list(self.cr.aggregate(query)) or [{}])[0]
        total_count = (result.get('total') or [{}])[0].get('n', 0)
        current_page = (skip // limit) + 1
        total_pages = ceil(total_count / limit) if limit else 1
        records = self.format_cr(result.get('records', []))
        self._hidratar_acompanantes(records)
        ingresos = self.get_count_ingresos_many([x.get('_id') for x in records])
        ultimos_ingresos = self.get_ultimo_ingreso_many([x.get('_id') for x in records])
        padres = self.get_pases_padre_many([self.extraer_id_padre(x) for x in records if x.get('url_padre')])
        for x in records:
            x['total_entradas'] = ingresos.get(x.get('_id'), 0)
            ultimo_ingreso = ultimos_ingresos.get(x.get('_id'), {})
            x['ultima_entrada'] = ultimo_ingreso.get('fecha_entrada', "")
            x['ultima_salida'] = ultimo_ingreso.get('fecha_salida', "")
            visita_a =[]
            v = x.pop('visita_a_nombre') if x.get('visita_a_nombre') else []
            d = x.get('visita_a_departamento',[])
            p = x.get('visita_a_puesto',[])
            e =  x.get('visita_a_user_id',[])
            i =  x.pop('visita_a_id_usuario', [])
            u =  x.get('visita_a_email',[])

            for idx, nombre in enumerate(v):
                emp = {'nombre':nombre}
                emp['departamento'] = d[idx] if idx < len(d) and d[idx] else [""]
                emp['puesto'] = p[idx] if idx < len(p) and p[idx] else [""]
                emp['user_id'] = e[idx] if idx < len(e) and self.unlist(e[idx]) else (
                    i[idx] if idx < len(i) and i[idx] else [""])
                emp['email'] = u[idx] if idx < len(u) and u[idx] else [""]
                visita_a.append(emp)
            x['visita_a'] = visita_a
            x['favoritos'] = x.get('favoritos') or ""
            x['motivo_visita'] = x.get('motivo_visita') or ""
            x['email'] = x.get('email') or ""
            x['empresa'] = x.get('empresa') or ""
            x['telefono'] = x.get('telefono') or ""

            for visita in x.get('visita_a', []):
                visita['departamento'] = visita['departamento'][0] if isinstance(visita.get('departamento'), list) and visita.get('departamento') else visita.get('departamento', "")
                visita['puesto'] = visita['puesto'][0] if isinstance(visita.get('puesto'), list) and visita.get('puesto') else visita.get('puesto', "")
                visita['user_id'] = visita['user_id'][0] if isinstance(visita.get('user_id'), list) and visita.get('user_id') else visita.get('user_id', "")
                visita['email'] = visita['email'][0] if isinstance(visita.get('email'), list) and visita.get('email') else visita.get('email', "")

            x['status_pase'] = x.get('estatus', "")
            x['autorizado_por'] = x.get('autorizado_por', "")
            x['grupo_areas_acceso'] = self._labels_list(x.pop('grupo_areas_acceso',[]), self.mf)
            x['grupo_instrucciones_pase'] = self._labels_list(x.pop('grupo_instrucciones_pase',[]), self.mf)
            x['habilitar_vehiculo'] = x.get('habilitar_vehiculo', True)
            x['habilitar_fotografia'] = x.get('habilitar_fotografia', True)
            x['habilitar_identificacion'] = x.get('habilitar_identificacion', True)
            x['url_padre']=x.get('url_padre','')
            x['pase_padre'] = {}
            if x['url_padre']:
                padre_id = self.extraer_id_padre(x)
                if padre_id:
                    x['pase_padre'] = padres.get(padre_id, {})
            x['grupo_vehiculos'] = self.format_vehiculos_simple(x.pop('grupo_vehiculos',[]))
            x['grupo_equipos'] = self.format_equipos_simple(x.pop('grupo_equipos',[]))
            x['comentarios'] = x['grupo_instrucciones_pase']
            x['created_by'] = x.get('created_by', "")
            comentarios = []
            for item in x.pop('comentarios', []):
                comentario_pase = item.get('comentario_pase', '')
                tipo_comentario = item.get('tipo_de_comentario', '')
                comentarios.append({
                    'comentario_pase': comentario_pase,
                    'tipo_comentario': tipo_comentario
                })
            x['comentarios'] = comentarios

            x.pop('visita_a_nombre', None)
            x.pop('visita_a_departamento', None)
            x.pop('visita_a_puesto', None)
            x.pop('visita_a_user_id', None)
            x.pop('visita_a_email', None)
        return  {
            "records": records,
            "total_records": total_count,
            "total_pages": total_pages,
            "actual_page": current_page,
            "records_on_page": len(records)
        }

    def get_more_info_conscessioned_articles(self, articles=[]):
        """
        Obtiene informacion adicional de los articulos de concesion
        Args:
            articles (list): Lista de articulos
        Returns:
            list: Lista de articulos con informacion adicional
        """
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.ACTIVOS_FIJOS,
                f"answers.{self.cons_f['_nombre_equipo']}": {"$in": articles}
            }},
            {"$project": {
                "_id": 0,
                "article_name": f"$answers.{self.cons_f['_nombre_equipo']}",
                "article_image": f"$answers.{self.cons_f['_imagen_equipo_concesion']}",
                "article_cost": f"$answers.{self.cons_f['_costo_equipo_concesion']}",
                # Horas para regresarlo; vacío si el equipo no tiene plazo capturado
                "article_plazo": f"$answers.{self.cons_f['_plazo_devolucion']}",
                "tipo_activo": f"$answers.{self.cons_f['tipo_activo']}"
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        return data

    def get_pass_img(self, qr_code):
        pdf_to_img = self.update_pass_img(qr_code)
        if pdf_to_img:
            #---$set directo a Mongo y no patch_multi_record: el patch cuenta como
            #   edicion y vuelve a disparar los flujos de correo/SMS del pase
            #   (pre registro con el pase en proceso) -> doble correo (2610-1398).
            res = self.cr.update_one(
                {'_id': ObjectId(qr_code), 'form_id': self.PASE_ENTRADA, 'deleted_at': {'$exists': False}},
                {'$set': {f"answers.{self.pase_entrada_fields['pdf_to_img']}": pdf_to_img}}
            )
            if res.matched_count:
                url = self.unlist(pdf_to_img).get('file_url') if len(pdf_to_img) > 0 else ''
                return url
            else:
                print('=============', qr_code)
                self.LKFException({'title': 'Error', 'msg': 'Hubo un error al actualizar los registros.'})
        return False

    def get_pdf(self, qr_code, template_id=None, name_pdf=None):
        return self.lkf_api.get_pdf_record(qr_code, template_id = template_id, name_pdf =name_pdf, send_url=True)

    def get_pdf_seg(self, qr_code, template_id=None, name_pdf=None):
        return self.lkf_api.get_pdf_record(qr_code, template_id = template_id, name_pdf =name_pdf, send_url=True)

    def get_pdf_incidencia(self, qr_code, name_pdf=None):
        """
        PDF de una incidencia con la plantilla v2 ("... Bitácora de incidencias v2").
        El id de la plantilla cambia por cuenta, por eso se busca por nombre; si la
        cuenta no la tiene se usa la plantilla por defecto de la forma.
        """
        templates = self.lkf_api.get_pdf_templates(self.BITACORA_INCIDENCIAS) or []
        template_id = next((t.get('id') for t in templates
                            if (t.get('name') or '').strip().lower().endswith('incidencias v2')), None)
        return self.lkf_api.get_pdf_record(qr_code, template_id=template_id, name_pdf=name_pdf, send_url=True)

    def get_pdf_multi(self, record_ids, name_pdf=''):
        templates = self.lkf_api.get_pdf_templates(self.PASE_ENTRADA) or []
        template_id = next((t.get('id') for t in templates if t.get('_type') == 'multiple-records'), None)
        # Sin plantilla multiple-records LinkaForm regresa un ZIP con PDFs sueltos
        if not template_id:
            return {'error': 'El PDF de pases con acompañantes no está configurado en esta cuenta. Contacta al administrador.'}
        records_uri = ['/api/infosync/form_answer/{}/'.format(rid) for rid in record_ids]
        res = self.lkf_api.get_pdf_record(records_uri, template_id=template_id, name_pdf=name_pdf)
        if res:
            res['_id'] = str(res.get('_id', ''))
        return res

    def paqueteria_search_fields(self):
        qf = self.paquetes_fields
        estatus = f"answers.{qf['estatus_paqueteria']}"
        # Llaves = las del panel de filtros (filters.py).
        return {
            'folio': {'label': 'Folio', 'paths': ['folio']},
            'quien_recibe_paqueteria': {'label': 'Destinatario', 'paths': [
                f"answers.{qf['quien_recibe_cat']}.{qf['quien_recibe_paqueteria']}",
                f"answers.{qf['quien_recibe_otro']}",
            ]},
            'proveedor': {'label': 'Proveedor', 'paths': [f"answers.{qf['proveedor_cat']}.{qf['proveedor']}"]},
            'estatus_paqueteria': {
                'label': 'Estatus',
                'paths': [estatus],
                'options': lambda: self.facet_distinct_options(self.PAQUETERIA, estatus),
            },
            'locker': {'label': 'Locker', 'paths': [f"answers.{qf['guardado_en_paqueteria']}"]},
            'area_paqueteria': {'label': 'Área', 'paths': [f"answers.{qf['area_paqueteria']}"]},
            'descripcion_paqueteria': {'label': 'Descripción', 'paths': [f"answers.{qf['descripcion_paqueteria']}"]},
        }

    def paqueteria_base_match(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[]):
        qf = self.paquetes_fields
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.PAQUETERIA,
        }
        if location:
            match_query[f"answers.{qf['ubicacion_paqueteria']}"] = location
        if locations:
            match_query[f"answers.{qf['ubicacion_paqueteria']}"] = {"$in": locations}
        if area:
            match_query[f"answers.{qf['area_paqueteria']}"] = area
        if status:
            match_query[f"answers.{qf['estatus_paqueteria']}"] = status
        return self.facet_date_match(match_query, f"answers.{qf['fecha_recibido_paqueteria']}", dateFrom, dateTo, filterDate)

    def get_search_fields_paqueteria(self):
        return self.search_fields_config(self.paqueteria_search_fields())

    def get_search_counts_paqueteria(self, location="", area="", status="", dateFrom="", dateTo="", filterDate="", locations=[], facets=[], candidates=[]):
        base_match = self.paqueteria_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        return self.count_facet_candidates(base_match, self.paqueteria_search_fields(), facets, candidates)

    def get_paquetes(self, location= "", area="", status="", dateFrom="", dateTo="", filterDate="", limit=None, skip=0, locations=[], facets=[]):
        qf = self.paquetes_fields
        match_query = self.paqueteria_base_match(location, area, status, dateFrom, dateTo, filterDate, locations)
        facet_conditions = self.build_facets_match(self.paqueteria_search_fields(), facets)
        if facet_conditions:
            match_query["$and"] = facet_conditions
        project = {
            "folio":"$folio",
            "_id":"$_id",
            'created_at':'$created_at',
            'ubicacion_paqueteria':f"$answers.{qf['ubicacion_paqueteria']}",
            'area_paqueteria': f"$answers.{qf['area_paqueteria']}",
            'fotografia_paqueteria':f"$answers.{qf['fotografia_paqueteria']}",
            'descripcion_paqueteria':f"$answers.{qf['descripcion_paqueteria']}",
            'quien_recibe_paqueteria':f"$answers.{qf['quien_recibe_cat']}.{qf['quien_recibe_paqueteria']}",
            'guardado_en_paqueteria': f"$answers.{qf['guardado_en_paqueteria']}",
            'fecha_recibido_paqueteria': f"$answers.{qf['fecha_recibido_paqueteria']}",
            'fecha_entregado_paqueteria': f"$answers.{qf['fecha_entregado_paqueteria']}",
            'estatus_paqueteria': f"$answers.{qf['estatus_paqueteria']}",
            'entregado_a_paqueteria': f"$answers.{qf['entregado_a_paqueteria']}",
            'fotografia_entrega_paqueteria': f"$answers.{qf['fotografia_entrega_paqueteria']}",
            'firma_entrega_paqueteria': f"$answers.{qf['firma_entrega_paqueteria']}",
            'proveedor': f"$answers.{qf['proveedor_cat']}.{qf['proveedor']}",
            'quien_recibe_otro': f"$answers.{qf['quien_recibe_otro']}",
        }

        def format_paquete(x):
            status = x.get('estatus_paqueteria', [])
            x['estatus_paqueteria'] = status.pop() if status else ""
            # Destinatario externo ("Otro"): va en un campo de texto, no en el catálogo de
            # empleados; se expone en la misma llave para que el front lo muestre igual.
            if not x.get('quien_recibe_paqueteria') and x.get('quien_recibe_otro'):
                x['quien_recibe_paqueteria'] = x['quien_recibe_otro']
            return x

        if limit is not None:
            return self.facet_paginated(match_query, project, limit, skip, format_paquete)

        # Formato anterior (lista; sin fecha, solo los últimos 25) para quien
        # todavía no pagina: front desplegado y app móvil.
        query = [
            {'$match': match_query },
            {'$project': project},
            {'$sort':{'created_at':-1}},
        ]
        if not filterDate:
            query.append(
                {"$limit":25}
            )
        return [format_paquete(x) for x in self.format_cr_result(self.cr.aggregate(query))]

    def get_pass_custom(self,qr_code):
        pass_selected= self.get_detail_access_pass(qr_code=qr_code)
        answers={}
        for key, value in pass_selected.items():
            if key == 'nombre' or \
               key == 'email' or \
               key == 'telefono' or \
               key == 'visita_a' or \
               key == 'ubicacion' or \
               key == 'fecha_de_expedicion' or \
               key == 'fecha_de_caducidad' or \
               key == "qr_pase" or \
               key == "pdf_to_img" or \
               key == "_id" or \
               key == "estatus" or \
               key == "foto" or \
               key == "identificacion" or \
               key == "grupo_equipos" or \
               key == "grupo_vehiculos" or \
               key == "google_wallet_pass_url" or \
               key == "limite_de_acceso" or \
               key == "empresa" or \
               key == "ubicaciones_geolocation" or \
               key == "habilitar_vehiculo" or \
               key == "habilitar_identificacion" or \
               key == "habilitar_fotografia" or \
               key == "acompanantes" or \
               key == "acompanantes_grupo" or \
               key == "url_padre" or \
               key == "estatus_pase_padre" or \
               key == "link_padre" or \
               key == "tipo_de_pase" or \
               key == "walkin" or \
               key == "google_wallet_pass_url":
                answers[key] = value
        answers['folio']= pass_selected.get("folio")
        return answers

    def get_range_dates(self, period, zona):
        now = arrow.now(zona)
        start_date = None
        end_date = None

        if period == 'today':
            start_date = now.floor('day')
            end_date = now.floor('day').shift(days=+1).shift(seconds=-1)
        elif period == 'yesterday':
            now = now.shift(days=-1)
            start_date = now.floor('day')
            end_date = now.floor('day').shift(days=+1).shift(seconds=-1)
        elif period == 'this_week':
            start_date = now.floor('week')
            end_date = now.ceil('week').shift(days=+1).shift(seconds=-1)
        elif period == 'last_week':
            start_date = now.shift(weeks=-1).floor('week')
            end_date = start_date.ceil('week').shift(seconds=-1)
        elif period == 'last_fifteen_days':
            start_date = now.shift(days=-15).floor('day')
            end_date = now.shift(days=+1).floor('day').shift(seconds=-1)
        elif period == 'this_month':
            start_date = now.floor('month')  # El primer día del mes
            end_date = now.ceil('month').shift(days=+1).shift(seconds=-1)
        elif period == 'last_month':
            start_date = now.replace(day=1, month=now.month-1, year=now.year).floor('day')
            end_date = start_date.shift(months=+1).shift(seconds=-1)
        elif period == 'this_year':
            start_date = now.replace(month=1, day=1, year=now.year).floor('day')
            end_date = now.shift(days=+1).floor('day').shift(seconds=-1)
        elif period == 'last_year':
            start_date = now.replace(month=1, day=1, year=now.year-1).floor('day')
            end_date = now.replace(month=12, day=31, year=now.year-1).shift(seconds=-1)

        if isinstance(start_date, arrow.Arrow):
            start_date = start_date.datetime.replace(tzinfo=None)

        if isinstance(end_date, arrow.Arrow):
            end_date = end_date.datetime.replace(tzinfo=None)

        return start_date, end_date

    def get_rondines_by_status(self, status_list=['programado', 'en_proceso']):
        query = [
            {'$match': {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_RONDINES,
                f"answers.{self.f['estatus_del_recorrido']}": {"$in": status_list},
            }},
            {'$project': {
                '_id': 1,
                'timezone': 1,
                'fecha_programacion': f"$answers.{self.f['fecha_programacion']}",
                'rondinero_id': f"$answers.{self.USUARIOS_OBJ_ID}.{self.mf['id_usuario']}",
                'answers': f"$answers"
            }},
        ]

        rondines = self.format_cr(self.cr.aggregate(query))
        return rondines

    def get_user_booths_availability(self, turn_areas=True):
        '''
        Regresa las castas configurados por usuario y su stats
        TODO, se puede mejorar la parte de la obtencion de la direccion para hacerlo en 1 sola peticion
        '''
        default_booth , user_booths = self.get_user_booth(search_default=False, turn_areas=turn_areas)
        user_booths.insert(0, default_booth)
        user_booths_with_area = []
        for booth in user_booths:
            booth_area = booth.get('area')
            if booth_area:
                location = booth.get('location')
                booth_status = self.get_booth_status(booth_area, location)
                booth['status'] = booth_status.get('status', 'Disponible')
                booth_address = self.get_area_address(location, booth_area)
                booth_address.pop('_id')
                booth_address.pop('folio')
                booth.update(booth_address)
                user_booths_with_area.append(booth)
        extra_locations = self.get_areas_extra_locations([(b.get('area'), b.get('location')) for b in user_booths_with_area])
        for booth in user_booths_with_area:
            booth['extra_locations'] = extra_locations.get((booth.get('area'), booth.get('location')), [])
        return user_booths_with_area

    def get_booth_locations(self, area, location):
        '''
        Ubicaciones en las que opera una caseta: la base y, si el área es multiubicación,
        sus ubicaciones extra (Accesos Parque Industrial). La base siempre va primero.
        '''
        if not location:
            return []
        extra = self.get_areas_extra_locations([(area, location)]).get((area, location), []) if area else []
        return [location] + extra

    def get_areas_extra_locations(self, areas):
        '''
        Ubicaciones extra de las áreas configuradas como "Multiple Ubicacion" = si.
        areas: lista de tuplas (area, ubicacion base).
        Regresa {(area, ubicacion base): [ubicaciones extra]} solo para las áreas multiubicación;
        las extra salen de "Accesos Parque Industrial" y no incluyen la ubicación base.
        '''
        areas = [(a, l) for a, l in areas if a and l]
        if not areas:
            return {}
        loc_f = self.Location.f
        area_names = list({a for a, _ in areas})
        multi_areas = self.cr.find({
            "deleted_at": {"$exists": False},
            "form_id": self.Location.AREAS_DE_LAS_UBICACIONES,
            f"answers.{loc_f['area']}": {"$in": area_names},
            f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{loc_f['location']}": {"$in": list({l for _, l in areas})},
            f"answers.{loc_f['multiple_ubicacion']}": "si",
        }, {f"answers.{loc_f['area']}": 1, f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{loc_f['location']}": 1})
        multi = set()
        for rec in multi_areas:
            ans = rec.get('answers', {})
            multi.add((ans.get(loc_f['area']), self.unlist(ans.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(loc_f['location']))))
        multi &= set(areas)
        if not multi:
            return {}

        # "Accesos Parque Industrial" referencia el área solo por nombre (no puede traer también
        # su ubicación: el catalog-detail choca con el id de la ubicación del grupo). Solo se
        # consideran áreas multiubicación, así que un nombre repetido solo es ambiguo si ambas
        # áreas están marcadas como multiubicación.
        parque_records = self.cr.find({
            "deleted_at": {"$exists": False},
            "form_id": self.ACCESOS_PARQUE_INDUSTRIAL,
            f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{loc_f['area']}": {"$in": list({a for a, _ in multi})},
        }, {"answers": 1})
        locations_by_area = {}
        for rec in parque_records:
            ans = rec.get('answers', {})
            area = self.unlist(ans.get(self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID, {}).get(loc_f['area']))
            for row in ans.get(self.f['parque_industrial_ubicaciones'], []) or []:
                loc = self.unlist(row.get(self.UBICACIONES_CAT_OBJ_ID, {}).get(loc_f['location']))
                if loc and loc not in locations_by_area.setdefault(area, []):
                    locations_by_area[area].append(loc)

        return {
            (area, base): [loc for loc in locations_by_area.get(area, []) if loc != base]
            for area, base in multi
        }

    def get_user_contacts(self):
        user_id = self.user['user_id']
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PASE_ENTRADA,
            "created_by_id": user_id
            }

        query = [
            {'$match': match_query },
            {'$group':{
                '_id':{
                    'nombre':f"$answers.{self.pase_entrada_fields['walkin_nombre']}"
                    },
                'email': {'$last':f"$answers.{self.pase_entrada_fields['walkin_email']}"},
                'empresa': {'$last':f"$answers.{self.pase_entrada_fields['walkin_empresa']}"},
                'fotografia': {'$last':f"$answers.{self.pase_entrada_fields['walkin_fotografia']}"},
                'identificacion': {'$last':f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"},
                'telefono': {'$last':f"$answers.{self.pase_entrada_fields['walkin_telefono']}"},
                }
            },
            {"$project":{
                "nombre":"$_id.nombre",
                "email":"$email",
                "empresa":"$empresa",
                "fotografia":"$fotografia",
                "identificacion":"$identificacion",
                "telefono":"$telefono",
            }},
            {'$sort':{'nombre':-1}},
            ]
        return self.format_cr(self.cr.aggregate(query))

    def check_in_aux_guard(self):
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.CHECKIN_CASETAS,
        }
        query = [
            {'$match': match_query},
            {'$unwind': f"$answers.{self.f['guard_group']}"},
            {'$project': {
                '_id': 1,
                'folio': "$folio",
                'created_at': "$created_at",
                'name': f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.f['worker_name_jefes']}",
                'user_id': {"$first": f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}"},
                'location': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['ubicacion']}",
                'area': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_area']}",
                'checkin_date': f"$answers.{self.f['guard_group']}.{self.f['checkin_date']}",
                'checkout_date': f"$answers.{self.f['guard_group']}.{self.f['checkout_date']}",
                'checkin_status': f"$answers.{self.f['guard_group']}.{self.f['checkin_status']}",
                'checkin_position': f"$answers.{self.f['guard_group']}.{self.f['checkin_position']}",
            }},
            {'$match': {'user_id': {'$ne': None}}},
            {'$sort': {'updated_at': -1}},
            {'$group': {
                '_id': {'user_id': '$user_id'},
                'name': {'$last': '$name'},
                'location': {'$last': '$location'},
                'area': {'$last': '$area'},
                'checkin_date': {'$last': '$checkin_date'},
                'checkout_date': {'$last': '$checkout_date'},
                'checkin_status': {'$last': '$checkin_status'},
                'checkin_position': {'$last': '$checkin_position'},
            }},
            {'$project': {
                '_id': 0,
                'user_id': '$_id.user_id',
                'name': '$name',
                'location': '$location',
                'area': '$area',
                'checkin_date': '$checkin_date',
                'checkout_date': '$checkout_date',
                'checkin_status': {'$cond': [{'$eq': ['$checkin_status', 'entrada']}, 'in', 'out']},
                'checkin_position': '$checkin_position',
            }},
        ]
        data = self.format_cr(self.cr.aggregate(query))
        res = {}
        for rec in data:
            status = 'in' if rec.get('checkin_status') in ['in', 'entrada'] else 'out'
            user_id = rec.get('user_id') or 0
            res[int(user_id)] = {
                'status': status,
                'name': rec.get('name'),
                'user_id': rec.get('user_id'),
                'location': rec.get('location'),
                'area': rec.get('area'),
                'checkin_date': rec.get('checkin_date'),
                'checkout_date': rec.get('checkout_date'),
                'checkin_position': rec.get('checkin_position')
            }
        return res

    def checkout_all(self, record_id=None):
        """
        WORK IN PROGRESS
        """
        if not record_id:
            self.LKFException({'title': 'Error', 'msg': 'No se proporciono el record_id'})

        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.CHECKIN_CASETAS,
                "_id": ObjectId(record_id),
            }},
            {"$limit": 1},
            {"$project": {
                "_id": 0,
                "empleados_dentro": f"$answers.{self.mf['guard_group']}"
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = {}
        if data:
            format_data = self.unlist(data)
            empleados_dentro = format_data.get('empleados_dentro', [])
            now_datetime = self.today_str('America/Monterrey', date_format='datetime')
            answers = {}
            format_empleados_dentro = {}
            employees_ids = []

            for index, empleado in enumerate(empleados_dentro):
                employees_ids.append(self.unlist(empleado.get('id_usuario', [])))

                if empleado.get('checkin_status') == 'entrada':
                    empleado['checkin_status'] = 'salida'
                    empleado['checkout_date'] = now_datetime

                item = {
                    self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID: {
                        self.mf['nombre_guardia_apoyo']: empleado.get('note_guard_close', ''),
                        self.mf['id_usuario']: empleado.get('id_usuario', [])
                    },
                    self.checkin_fields['nombre_suplente']: empleado.get('nombre_suplente', ''),
                    self.checkin_fields['checkin_position']: empleado.get('checkin_position', ''),
                    self.checkin_fields['checkin_status']: empleado.get('checkin_status', ''),
                    self.checkin_fields['checkin_date']: empleado.get('checkin_date', ''),
                    self.checkin_fields['checkout_date']: empleado.get('checkout_date', ''),
                }
                format_empleados_dentro[str(index)] = item

            answers[self.mf['guard_group']] = format_empleados_dentro
            answers[self.checkin_fields['checkin_type']] = 'cerrada'
            answers[self.checkin_fields['boot_checkout_date']] = now_datetime
            # response_checkout_all = self.lkf_api.patch_multi_record(answers=answers, form_id=self.CHECKIN_CASETAS, record_id=[record_id])
            # print('response', simplejson.dumps(response_checkout_all, indent=4))
            print('employees_ids', list(set(employees_ids)))

    def get_employee_checkin_status_by_id(self, user_id, location, area):
        """
        Obtiene el estado de checkin de un empleado
        Args:
            user_id (int): ID del usuario

        Returns:
            dict: Estado de checkin del usuario
        """

        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
        }

        query = [
            {'$match': match_query},
            {'$unwind': f"$answers.{self.f['guard_group']}"},
            {'$match': {
                f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}": {"$exists":True},
                f"answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}": {"$in": [user_id]},
            }},
            {'$addFields': {
                'priority': {
                    '$cond': [{'$eq': [f"$answers.{self.f['guard_group']}.{self.f['checkin_status']}", 'entrada']}, 1, 0]
                }
            }},
            {'$sort': {'priority': -1, 'created_at': -1}},
            {'$limit': 1},
            {'$project': {
                '_id': 1,
                'folio': "$folio",
                'created_at': "$created_at",
                'name': f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.f['worker_name_jefes']}",
                'user_id': {"$first":f"$answers.{self.f['guard_group']}.{self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID}.{self.mf['id_usuario']}"},
                'location': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['ubicacion']}",
                'area': f"$answers.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_area']}",
                'checkin_date': f"$answers.{self.f['guard_group']}.{self.f['checkin_date']}",
                'checkout_date': f"$answers.{self.f['guard_group']}.{self.f['checkout_date']}",
                'checkin_status': f"$answers.{self.f['guard_group']}.{self.f['checkin_status']}",
                'checkin_position': f"$answers.{self.f['guard_group']}.{self.f['checkin_position']}",
                'nombre_suplente': f"$answers.{self.f['guard_group']}.{self.checkin_fields['nombre_suplente']}",
            }},
            {'$group':{
                '_id': {
                    'user_id':'$user_id',
                },
                'name': {'$last':'$name'},
                'location': {'$last':'$location'},
                'area': {'$last':'$area'},
                'checkin_date': {'$last':'$checkin_date'},
                'checkout_date': {'$last':'$checkout_date'},
                'checkin_status': {'$last':'$checkin_status'},
                'checkin_position': {'$last':'$checkin_position'},
                'folio': {'$last':'$folio'},
                'id_register': {'$last':'$_id'},
                'nombre_suplente': {'$last':'$nombre_suplente'},
            }},
            {'$project':{
                '_id': 0,
                'user_id': '$_id.user_id',
                'name': '$name',
                'location': '$location',
                'area': '$area',
                'checkin_date': '$checkin_date',
                'checkout_date': '$checkout_date',
                'checkin_status': {'$cond': [ {'$eq':['$checkin_status','entrada']},'in','out']},
                'checkin_position': '$checkin_position',
                'folio': '$folio',
                'id_register': '$id_register',
                'nombre_suplente': '$nombre_suplente',
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = {}
        if data:
            record = self.unlist(data)
            status = 'in' if record.get('checkin_status') in ['in', 'entrada'] else 'out'
            #! Los roles se guardan en REGISTRO_ASISTENCIA, no en CHECKIN_CASETAS.
            attendance_images = self.get_attendance_images(record.get('user_id'))
            format_data = {
                'status':status,
                'name': record.get('name'),
                'folio': record.get('folio'),
                '_id': str(record.get('id_register')),
                'user_id': record.get('user_id'),
                'location':record.get('location'),
                'area':record.get('area'),
                'checkin_date':record.get('checkin_date'),
                'checkout_date':record.get('checkout_date'),
                'checkin_position':record.get('checkin_position'),
                'nombre_suplente':record.get('nombre_suplente',""),
                'roles': self.flatten_roles(attendance_images.get('roles', []))
            }
        return format_data

    def get_shift_data(self, booth_location=None, booth_area=None, search_default=True):
        """
        Se obtienen los datos del turno.

        Args:
            booth_location (str, optional): Ubicacion de la caseta. Defaults to None.
            booth_area (str, optional): Area de la caseta. Defaults to None.
            search_default (bool, optional): Buscar caseta por defecto. Defaults to True.

        Returns:
            dict: Datos del turno.
        """
        load_shift_json = {}
        guard = None
        username = self.user.get('username')
        user_id = self.user.get('user_id')
        email = self.user.get('email')

        #! Se obtiene la informacion del usuario, si esta dentro o fuera de turno.
        this_user = self.get_employee_checkin_status_by_id(user_id, booth_location, booth_area)
        if not this_user:
            this_user = self.get_employee_data(user_id=user_id, get_one=True)
            this_user['name'] = this_user.get('worker_name','')

        #! Se obtienen los puestos de guardia configurados.
        user_booths = []
        guards_positions = self.config_get_guards_positions()
        if not guards_positions:
            return self.LKFException({'title': 'Advertencia', 'msg': 'No existen puestos de guardias configurados.'})

        check_aux_guard = self.check_in_aux_guard()
        if this_user and this_user.get('status') == 'out':
            #! Si el usuario esta fuera de turno, se verifica si se encuentra como guardia de apoyo para obtener la informacion del usuario.
            for aux_id, aux_data in check_aux_guard.items():
                if aux_id == user_id:
                    this_user = aux_data
                    this_user['status'] = 'in' if aux_data.get('status') == 'in' else 'out'
                    this_user['location'] = aux_data.get('location')
                    this_user['area'] = aux_data.get('area')
                    this_user['checkin_date'] = aux_data.get('checkin_date')
                    this_user['checkout_date'] = aux_data.get('checkout_date')
                    this_user['checkin_position'] = aux_data.get('checkin_position')

        #! Si el usuario esta dentro de turno, se obtienen los guardias de apoyo registrados con el.
        if this_user and this_user.get('status') == 'in':
            location_employees = {self.chife_guard: {}, self.support_guard:[]}
            booth_area = this_user['area']
            booth_location = this_user['location']
            for aux_id, aux_data in check_aux_guard.items():
                if aux_id == user_id:
                    guard = aux_data
                if aux_data.get('status') == 'in' \
                    and aux_data.get('location') == booth_location \
                    and aux_data.get('area') == booth_area \
                    and aux_data.get('user_id') != user_id:
                    location_employees[self.support_guard].append(aux_data)
        else:
            #! Si el usuario esta fuera de turno, se obtienen los guardias disponibles.
            default_booth , user_booths = self.get_user_booth(search_default=False)
            if not default_booth and not user_booths:
                context = {
                    "information": "Este usuario no esta configurado con Turnos"
                }
                load_shift_json["context"] = context
                return load_shift_json
            if not booth_location:
                booth_location = default_booth.get('location', '')
                booth_area = default_booth.get('area', '')
            if not default_booth:
                return self.LKFException({'title': 'Advertencia', 'msg': 'No se encontro la caseta por defecto, revisa la configuracion.'})

            location_employees = self.get_booths_guards(booth_location, booth_area, solo_disponibles=True)
            guard = self.get_user_guards(location_employees=location_employees)
            if not guard:
                #! Si el usuario no esta configurado como guardia se agrega su informacion general.
                common_user = {
                    "user_id": self.unlist(this_user.get('usuario_id')),
                    "name": this_user.get('name'),
                    "location": booth_location,
                    "area": booth_area,
                    "config_exception": {
                        "title": "Configuracion",
                        "msg": "El usuario no esta configurado correctamente, faltan configuraciones para Turnos."
                    }
                }
                load_shift_json["guard"] = common_user
                return load_shift_json

        #! Se agregan las fotos de los guardias y se filtran los guardias de apoyo.
        location_employees = self.set_employee_pic(location_employees)
        support_guards = location_employees.get('guardia_de_apoyo', [])
        for idx, guard in enumerate(support_guards):
            if guard.get('user_id') == user_id:
                support_guards.pop(idx)
                break
        location_employees['guardia_de_apoyo'] = support_guards

        #! Se obtienen los detalles de la caseta..
        booth_address = self.get_area_address(booth_location, booth_area)
        load_shift_json["location"] = {
            "name":  booth_location,
            "area": booth_area,
            "city": booth_address.get('city'),
            "state": booth_address.get('state'),
            "address": booth_address.get('address'),
            "extra_locations": self.get_areas_extra_locations([(booth_area, booth_location)]).get((booth_area, booth_location), []),
        }

        #! Si el último checkin está cerrado pero existe uno huérfano abierto,
        #! lo cerramos con la hora de cierre del registro más reciente.
        open_statuses = ['entrada', 'apertura', 'disponible', 'abierta']
        last_checkin = self.get_last_checkin(booth_location, booth_area)
        if last_checkin.get('checkin_type') not in open_statuses:
            orphaned = self.get_open_checkin(booth_location, booth_area)
            if orphaned:
                self.close_orphaned_checkin(orphaned, last_checkin)

        #! Se obtienen los detalles del turno.
        load_shift_json["booth_stats"] = self.get_page_stats( booth_area, booth_location, "Turnos")
        load_shift_json["booth_status"] = self.get_booth_status(booth_area, booth_location)
        load_shift_json["support_guards"] = location_employees.get(self.support_guard, "")
        load_shift_json["guard"] = self.update_guard_status(guard, this_user)
        load_shift_json["notes"] = self.get_list_notes(booth_location, booth_area, status='abierto')
        load_shift_json["user_booths"] = user_booths
        load_shift_json["booth_config"] = self.get_booth_config(booth_location)
        print(simplejson.dumps(load_shift_json, indent=4))
        return load_shift_json

    def get_user_last_checkin(self, user_id=False):
        if not user_id:
            user_id = self.user.get('user_id')
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            **self.owner_match(user_id),
            }
        query = [
            {'$match': match_query },
            {'$project': self.proyect_format(self.checkin_fields)},
            {'$sort':{'updated_at':-1}},
            {'$limit':1}
            ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def get_user_guards(self, location_employees=[]):
        location_guards = []
        for clave in ["guardia_de_apoyo", "guardia_lider"]:
            if location_employees.get(clave):
                for usuario in location_employees[clave]:
                    if usuario.get("user_id") == self.user.get('user_id'):
                        location_guards = location_employees[clave]

        location_employees = location_guards

        for employee in location_employees:
            if employee.get('user_id',0) == self.user.get('user_id'):
                    return employee
        return None

    def get_guards_booths(self, location, area):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CHECKIN_CASETAS,
            f"answers.{self.mf['catalog_guard']}.{self.mf['ubicacion']}":location,
            f"answers.{self.mf['catalog_guard']}.{self.mf['nombre_area']}":area,
            f"answers.{self.checkin_fields['checkin_type']}":'apertura',
        }
        query = [
            {'$match': match_query },
            {'$project': {
                "_id": 1,
                'created_at':'$created_at',
                "folio": "$folio",
                "name": f"$answers.{self.mf['guard_group']}.{self.mf['catalog_guard_close']}.{self.mf['nombre_guardia_apoyo']}",
            }},
            {'$sort':{'created_at':-1}},
            {'$limit':1},
        ]
        #return self.format_cr_result(self.format_cr_result(self.cr.aggregate(query)))
        response = self.format_cr_result(self.format_cr_result(self.cr.aggregate(query)))
        if len(response) == 1:
            list_guards = response[0].get('name',[])
            return list_guards
        else:
            return []

    def get_valiaciones_certificado(self, certificacion, id_user, empresa=None, detail=False):
        cert = self.get_certificacion(certificacion, id_user, empresa=empresa)
        if cert:
            return self.do_validacion_certificado(cert, detail=detail)
        else:
            return 'No Encontrado'

    def user_in_facility(self, status_visita):
        """
        Si envias un registro con entrada quiere regresa Verdadero, si
        """
        if not status_visita:
            return False
        elif status_visita in ('entrada'):
            return True
        else:
            return False

    def is_boot_available(self, location, area):
        self.last_check_in = self.get_last_checkin(location, area)
        last_status = True if self.last_check_in.get('checkin_type') == 'abierta' else False
        return last_status

    def LKFResponse(self, msg={}):
        """
        Proporciona un mensaje de respuesta con el formato utilizado en LKF

        Args:
            msg ({
                title: str,
                label: str,
                msg: str,
                icon: str,
                type: str,
                status: int
            }): Un diccionario con la informacion del mensaje

        Returns:
            dict: Un diccionario con la informacion del mensaje
        """
        title_default = "Addons Statement"
        type_default  = "success"
        label_default = "Addons Statement"
        icon_default = "fa-circle-check"
        status_default = 200
        msg_dict = {}

        if not isinstance(msg, dict):
            return 'Error: El mensaje debe ser un diccionario'

        msg_dict['title'] = msg.get('title', title_default)
        msg_dict['label'] = msg.get('label', label_default)
        msg_dict['msg'] = [msg.get('msg', "Something went wrong")]
        msg_dict['icon'] = msg.get('icon', icon_default)
        msg_dict['type'] = msg.get('type', type_default)
        msg_dict["status"] = msg.get('status', status_default)

        return msg_dict

    def set_checkout_employees(self, checkin={}, employee_list=[], replace=True):
        # Establece los empleados para check-out.

        if not replace:
            checkin[self.f['guard_group']] = employee_list
        elif employee_list and replace:
            checkin[self.f['guard_group']] += [
                {self.f['employee_position']:'guardiad_de_apoyo',
                 self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID:
                   {self.f['worker_name_b']:guard.get('name'),
                   }}
                    for guard in employee_list ]
        return checkin

    def search_pass(self, qr_code=None, location=None):
        # Busca el pase de acceso con el código QR o ubicación

        if not qr_code and not location:
            msg = "Debes de proveer qr_code o location"
            self.LKFException(msg)
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PASE_ENTRADA,
            }
        if qr_code:
            match_query.update({"_id":ObjectId(qr_code)})
        if location:
            match_query.update({f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.f['location']}":location})
        query = [
            {'$match': match_query },
            {'$project': self.proyect_format(self.mf)},
            {'$sort':{'updated_at':-1}},
            {'$limit':1}
            ]
        return self.format_cr_result(self.cr.aggregate(query), get_one=True)

    def extraer_id_padre(self, access_pass):
        """
        Extrae el _id del pase padre a partir de url_padre / link_padre.
        Soporta ambos formatos vistos en la data:
        - .../pase-update?id=<ID>&user=...
        - .../records/detail/<ID>
        """
        url_padre = access_pass.get('url_padre') or access_pass.get('link_padre') or ''
        if not url_padre:
            return None

        match = re.search(r'[?&]id=([a-fA-F0-9]{24})', url_padre)
        if match:
            return match.group(1)

        match = re.search(r'/detail/([a-fA-F0-9]{24})', url_padre)
        if match:
            return match.group(1)

        return None

    def search_access_pass(self, qr_code=None, location=None):
        """
        Busca pases de acceso
        Si se entega el puro qr_code, se entrega la info de QR code
        Si se entrega el qr_code con location y area, te valida si el qr es valido para dicha area
        Si NO entregas el qr_code, te regresa todos los qr de dicha area y ubicacion
        Si no entregas nada, te regrea un warning...
        """
        last_move = {}
        if self.validate_value_id(qr_code):
            last_moves = self.get_list_last_user_move(qr_code, limit=10)
            if len(last_moves) > 0:
                last_move = last_moves[0]

            gafete_info = {}
            access_pass = self.get_detail_access_pass(qr_code)

            if not last_move or last_move.get('status_visita') == 'salida':
                tipo_movimiento = 'Entrada'
                access_pass['grupo_vehiculos'] = self.format_vehiculos_simple(access_pass.get('grupo_vehiculos', []))
                access_pass['grupo_equipos'] = self.format_equipos_simple(access_pass.get('grupo_equipos', []))
                print("entrada", access_pass['grupo_vehiculos'])
            else:
                gafete_info['gafete_id'] = last_move.get('gafete_id')
                gafete_info['locker_id'] = last_move.get('locker_id')
                access_pass['grupo_vehiculos'] = self.format_vehiculos_simple(last_move.get('vehiculos', []))
                access_pass['grupo_equipos'] = self.format_equipos_simple(last_move.get('equipos', []))
                tipo_movimiento = 'Salida'
                print("salida", access_pass['grupo_vehiculos'], access_pass['grupo_equipos'])
                print("last_move", simplejson.dumps(last_move, indent=4))

            # --- Last Access ---
            access_pass['ultimo_acceso'] = last_moves
            access_pass['tipo_movimiento'] = tipo_movimiento
            access_pass['gafete_id'] = gafete_info.get('gafete_id')
            access_pass['locker_id'] = gafete_info.get("locker_id")
            access_pass['status_pase'] = self.unlist(access_pass.get('estatus', "")).title() or ""
            access_pass['limitado_a_dias'] = access_pass.get('limitado_a_dias', '')
            access_pass['limitado_a_acceso'] = access_pass.get('limite_de_acceso', '')
            access_pass['config_dia_de_acceso'] = access_pass.get('config_dia_de_acceso', "").replace("_", " ")
            total_entradas = self.get_count_ingresos(qr_code)
            access_pass['total_entradas'] = total_entradas.get('total_records') if total_entradas else "0"
            # El front (credential.tsx) pinta "Visita a" con name/email/telefono;
            # get_detail_access_pass ya arma esa info en visita_a.
            access_pass['anfitrions_data'] = access_pass.get('visita_a_details') or [
                {**v, 'name': v.get('nombre', '')} for v in access_pass.get('visita_a', [])
            ]

            if access_pass.get('grupo_areas_acceso'):
                for area in access_pass['grupo_areas_acceso']:
                    area['status'] = self.get_area_status(access_pass['ubicacion'], area['nombre_area'])

            # --- Pase padre y acompañantes vinculados ---
            pase_padre = None

            if access_pass.get('url_padre'):
                # Este pase es un HIJO (acompañante): buscamos el padre completo
                padre_id_match = re.search(r'/records/detail/([a-fA-F0-9]{24})', access_pass['url_padre'])
                if padre_id_match:
                    padre_id = padre_id_match.group(1)
                    try:
                        pase_padre = self.get_detail_access_pass(padre_id)
                    except Exception as e:
                        print(f"Error obteniendo pase padre completo {padre_id}: {e}")
                        pase_padre = None

                grupo_completo = pase_padre.get('acompanantes_grupo', []) if pase_padre else []
            else:
                # Este pase YA ES el padre: usamos su propio acompanantes_grupo
                grupo_completo = access_pass.get('acompanantes_grupo', [])

            # Excluimos al propio pase consultado de la lista de "otros acompañantes"
            acompanantes_pases = [
                a for a in grupo_completo if a.get('qr_code') != qr_code
            ]

            # Si hay un padre distinto al pase consultado, lo agregamos al array marcado como padre
            if pase_padre:
                pase_padre['es_padre'] = True
                acompanantes_pases.insert(0, pase_padre)

            access_pass['pase_padre'] = pase_padre
            access_pass['acompanantes_pases'] = acompanantes_pases

            return access_pass
        else:
            return self.LKFException({"status_code": 400, "msg": 'El parametro para QR, no es valido'})

    def search_pass_by_status(self, status, query_update=None):
        match_query = {
            'form_id':self.PASE_ENTRADA,
            'deleted_at':{'$exists':False},
            f"answers.{self.pase_entrada_fields['status_pase']}":status,
        }
        if query_update:
            match_query.update(query_update)

        query = [
            {"$match":match_query},
            {'$project':
                {
                    '_id': 1,
                    'folio': "$folio",
                    'favoritos':f"$answers.{self.pase_entrada_fields['favoritos']}",
                    'ubicacion': f"$answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}",
                    'nombre': {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['nombre_visita']}",
                        f"$answers.{self.mf['nombre_pase']}"]},
                    'estatus': f"$answers.{self.pase_entrada_fields['status_pase']}",
                    'empresa': {"$ifNull":[
                         f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}",
                         f"$answers.{self.mf['empresa_pase']}"]},
                    'email':  {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['email_vista']}",
                        f"$answers.{self.mf['email_pase']}"]},
                    'telefono': {"$ifNull":[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['telefono']}",
                        f"$answers.{self.mf['telefono_pase']}"]},
                    'fecha_desde_visita': f"$answers.{self.mf['fecha_desde_visita']}",
                    'fecha_desde_hasta':{'$ifNull':[
                        f"$answers.{self.mf['fecha_desde_hasta']}",
                        f"$answers.{self.mf['fecha_desde_visita']}"]
                        },
                    'identificacion': {'$ifNull':[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['identificacion']}",
                        f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"]},
                    'foto': {'$ifNull':[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['foto']}",
                        f"$answers.{self.pase_entrada_fields['walkin_fotografia']}"]},
                    'visita_a_nombre':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['nombre_empleado']}",
                    'visita_a_puesto':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['puesto_empleado']}",
                    'visita_a_departamento':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['departamento_empleado']}",
                    'visita_a_user_id':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['user_id_empleado']}",
                    'visita_a_email':
                        f"$answers.{self.mf['grupo_visitados']}.{self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID}.{self.mf['email_empleado']}",
                    'motivo_visita':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}.{self.mf['motivo']}",
                    'tipo_de_pase':f"$answers.{self.pase_entrada_fields['perfil_pase']}",
                    'tema_cita':f"$answers.{self.pase_entrada_fields['tema_cita']}",
                    'descripcion':f"$answers.{self.pase_entrada_fields['descripcion']}",
                    'tipo_visita': f"$answers.{self.pase_entrada_fields['tipo_visita']}",
                    'limite_de_acceso': f"$answers.{self.mf['config_limitar_acceso']}",
                    'config_dia_de_acceso': f"$answers.{self.mf['config_dia_de_acceso']}",
                    'identificacion': {'$ifNull':[
                        f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['identificacion']}",
                        f"$answers.{self.pase_entrada_fields['walkin_identificacion']}"]},
                    'limitado_a_dias':f"$answers.{self.mf['config_dias_acceso']}",
                    'perfil_pase':f"$answers.{self.CONFIG_PERFILES_OBJ_ID}",
                    'tipo_de_comentario': f"$answers.{self.mf['tipo_de_comentario']}",
                    'tipo_fechas_pase': f"$answers.{self.mf['tipo_visita_pase']}",
                    'enviar_correo_pre_registro': f"$answers.{self.pase_entrada_fields['enviar_correo_pre_registro']}",
                    'enviar_correo': f"$answers.{self.pase_entrada_fields['enviar_correo']}",
                    'grupo_areas_acceso': f"$answers.{self.mf['grupo_areas_acceso']}",
                    'grupo_equipos': f"$answers.{self.mf['grupo_equipos']}",
                    'grupo_vehiculos': f"$answers.{self.mf['grupo_vehiculos']}",
                    'grupo_instrucciones_pase': f"$answers.{self.mf['grupo_instrucciones_pase']}",
                    'comentario': f"$answers.{self.mf['grupo_instrucciones_pase']}",
                    'comentario_area_pase':f"$answers.{self.mf['commentario_area']}",
                }
            },
            {'$sort':{'_id':-1}},
            # {'$limit':10}
        ]
        return self.format_cr(self.cr.aggregate(query))

    def set_boot_status(self, checkin_type):
        if checkin_type == 'in':
            set_boot_status = 'abierta'
        elif checkin_type == 'out':
            set_boot_status = 'cerrada'
        return set_boot_status

    def set_employee_pic(self, employees):
        employee_ids = []
        for a, x in employees.items():
            if type(x) == list:
                for y in x:
                    employee_ids.append(y['user_id'])
            else:
                if x:
                    employee_ids.append(x['user_id'])
        pics = self.get_employee_pic(employee_ids)
        for a, x in employees.items():
            if type(x) == list:
                for y in x:
                    u_id = y['user_id']
                    if isinstance(u_id, list):
                        u_id = u_id[0] if u_id else None
                    if u_id and pics.get(u_id):
                        y['picture'] = pics[u_id]
            else:
                if x:
                    u_id = int(x['user_id'])
                    if pics.get(u_id):
                        x['picture'] = pics[u_id]
                    employee_ids.append(x['user_id'])
        return employees

    def get_cantidad_pendiente(self, record, move, status):
        devluciones = record.get('grupo_equipos_devolucion',[])
        moves_by_ids = {e['id_movimiento']:e for e in record['grupo_equipos']}
        totals = {}
        move_id = move['id_movimiento']
        for dev in devluciones:
            t_move_id = dev['id_movimiento_devolucion']
            cant = dev['cantidad_devolucion']
            totals[t_move_id] = totals.get(t_move_id, 0) + cant

        cant_concesion = moves_by_ids[move_id]['cantidad_equipo_concesion']
        nombre_equipo = moves_by_ids[move_id]['nombre_equipo']
        ya_devuelto = totals.get(move_id,0)

        if status == 'total':
            esta_devolucion = cant_concesion - totals.get(move_id,0)
        else:
            esta_devolucion = move['cantidad_devuelta']

        pendiente = cant_concesion - esta_devolucion - totals.get(move_id,0)
        if pendiente < 0:
            msg = f"Se concesionaron {cant_concesion} del equipo {nombre_equipo}. "
            msg += f"Estas tratando de regresar: {esta_devolucion}. "
            msg += f"Ya habias devuelto: {totals.get(move_id,0)}. "
            msg += f"Esto te pondria en una devoluicion negativa de: {pendiente}. "
            msg += "Revisa bien la cantidad colega."
            self.LKFException({'msg':msg,"title":'Advertencia'})


        return pendiente

    def get_catalogo_paquetes(self):
        catalog_id = self.PROVEEDORES_CAT_ID
        form_id= self.PAQUETERIA
        return self.lkf_api.catalog_view(catalog_id, form_id)

    def get_cantidades_de_pases(self, x_empresa=False):
        print('entra a get_cantidades_de_pases')
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PASE_ENTRADA,
        }

        proyect_fields = {
            '_id':1,
            'folio': f"$folio",
            'estatus':f"$answers.{self.pase_entrada_fields['status_pase']}",
            'empresa': { "$first" : f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}"},
            'nombre': f"$answers.{self.mf['nombre_pase']}",
            'nombre_perfil': f"$answers.{self.pase_entrada_fields['nombre_perfil']}",
            'fecha_hasta_pase': f"$answers.{self.pase_entrada_fields['fecha_hasta_pase']}",
            'created_at': 1
        }

        match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":{'$exists': True}})

        post_project_match = {}

        group_by = {
                '_id':{
                    'estatus': '$estatus',
                    },
                'cantidad': {'$sum': 1},
                }

        if x_empresa:
            post_project_match = {
                "$and": [
                    {'empresa': {"$ne": None}},
                    {'empresa': {"$ne": ""}}
                ]
            }

            group_by = {
                '_id':{
                    'empresa':'$empresa',
                    'estatus': '$estatus',
                    },
                'cantidad': {'$sum': 1},
            }

        query = [
            {'$match': match_query },
            {'$project': proyect_fields},
            {'$match': post_project_match},
            {'$group': group_by}
        ]

        records = self.format_cr(self.cr.aggregate(query))
        print('/////////records', records)
        return  records

    def get_cantidades_de_pases_x_persona(self, contratista=None):
        print('entra a get_cantidades_de_pases_x_persona')
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.PASE_ENTRADA,
        }

        if contratista:
            match_query.update({f"answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}":contratista})

        proyect_fields = {
            '_id':1,
            'folio': f"$folio",
            'estatus':f"$answers.{self.pase_entrada_fields['status_pase']}",
            'empresa': { "$first" : f"$answers.{self.VISITA_AUTORIZADA_CAT_OBJ_ID}.{self.mf['empresa']}"},
            'nombre': f"$answers.{self.mf['nombre_pase']}",
            'nombre_perfil': f"$answers.{self.pase_entrada_fields['nombre_perfil']}",
            'fecha_hasta_pase': f"$answers.{self.pase_entrada_fields['fecha_hasta_pase']}",
            'created_at': 1
        }

        match_query.update({f"answers.{self.pase_entrada_fields['status_pase']}":{'$exists': True}})

        group_by = {
                '_id':{
                    'folio':'$folio',
                    'nombre': '$nombre',
                    'empresa': '$empresa',
                    'nombre_perfil': '$nombre_perfil',
                    'fecha_hasta_pase': '$fecha_hasta_pase',
                    }
                }


        query = [
            {'$match': match_query },
            {'$project': proyect_fields},
            {'$group': group_by}
        ]

        records = self.format_cr(self.cr.aggregate(query))
        print('/////////records', records)
        return  records

    def update_article_concessioned(self, data, record_id):
        """
            Funcion que devuelve o actualiza estado de los articulos concesionados
            Si recive el status 'return', va a comparar con los datos que se estan enviando.
            Y despues de consultar el folio, va a poner todos los equipos como devueltos, con la condicion general.
            Donde status puedes ser "total" o "parcial"
            Args:
                record_id "str": _id del registro
                data "json": json con la informacin de la devolucion
                data.status (str) :
                data.state (str) : "complete"|"lost"|"damage" es el estado del equipo global. Sirve en caso de que sea
                data.quien_entrega (str) : Nombre de quien entrega,
                data.identificacion_entrega (list) : lista de documentos de indtificaiocn tipo archivo
                data.evidencia(list) : lista de fotos de envidencia de entrega
                ** opcional
                data.company (str) : Nombre Empresa en caso de no se ermpleado
                data.comentarios (str) : Comentario de la entrega
            return:
                folio: folio acutalizado
                update_date:
                error:
        """
        answers = {}
        record = self.get_record_by_id(record_id)

        rec = self.format_cr([record,], get_one=True, ids_label_dct=self.cons_f)
        fecha = self.today_str(tz_name=self.user.get('timezone'),date_format='datetime')
        status = data.get('status')
        forzar_dev = data.get('forzar_dev', False)
        # Quien dio click en "Forzar devolucion" es el usuario logueado, no quien_entrega.
        # El guardia que recibe es el usuario logueado (va en cada devolución, en "Recibió").
        recibio = self._nombre_usuario_logueado()
        forzada_por = recibio if forzar_dev else None
        if rec['status_concesion'] == "cancelado":
            self.LKFException(f"No es posible devolver o modifcar una concesion  {rec['folio']}")
        if rec['status_concesion'] == "devuelto":
            self.LKFException(f"La Conecsion con folio: {rec['folio']} ya se encuentra devuelta.")
        if not status:
            self.LKFException(f"Status de devolucion de proporcionada.")

        # Inicializamos lista de devlucion de equipos
        record['answers'][self.cons_f['grupo_equipos_devolucion']] = record['answers'].get(self.cons_f['grupo_equipos_devolucion'],[])
        pendiente_by_move_id = {}

        if status == "total":
            if not data.get('state'):
                self.LKFException(f"Para poder realizar una devolucion total hay que indicar el Estado de la devolucion.")
            record['answers'][self.cons_f["fecha_cierre_concesion"]] = fecha


            for eq in record['answers'].get(self.cons_f['grupo_equipos'],[]):
                dev = {}
                eq[self.cons_f['status_concesion_equipo']] = "devuelto"
                eq[self.cons_f['cantidad_equipo_devuelto']]  = eq[self.cons_f['cantidad_equipo_concesion']]
                eq[self.cons_f['cantidad_equipo_pendiente']]  = 0

                #devolucion de equipos
                dev[self.cons_f['fecha_devolucion_concesion']]  = fecha
                dev[self.cons_f['id_movimiento_devolucion']]  = eq[self.cons_f['id_movimiento']]
                # get_cantidad_pendiente regresa lo que queda pendiente (en total siempre 0),
                # se usa solo para validar; lo devuelto es lo que faltaba tras devoluciones parciales.
                eq_fmt = self.format_cr([eq],get_one=True, ids_label_dct=self.cons_f)
                self.get_cantidad_pendiente(rec, eq_fmt, status)
                ya_devuelto = sum(
                    d.get('cantidad_devolucion', 0) for d in rec.get('grupo_equipos_devolucion', [])
                    if d.get('id_movimiento_devolucion') == eq_fmt['id_movimiento'])
                dev[self.cons_f['cantidad_devolucion']]  = eq_fmt['cantidad_equipo_concesion'] - ya_devuelto
                dev[self.cons_f['estatus_equipo']]  = self.status_equipo_dict[data.get('state')]
                dev[self.cons_f['quien_entrega']] =  data.get('quien_entrega')
                dev[self.cons_f['quien_entrega_company']] =  data.get('quien_entrega_company', data.get('company'))
                dev[self.cons_f['entregado_por']] =  data.get('entregado_por')
                # En devolucion total la evidencia viene en la raiz del request, no en cada equipo
                dev[self.cons_f['evidencia_entrega']] =  data.get('evidencia',  data.get('evidencia_entrega'))
                dev[self.cons_f['comentario_entrega']] = data.get('comentario_entrega', data.get('comenario_entrega', data.get('comentarios')))
                dev[self.cons_f['identificacion_entrega']] = data.get('identificacion_entrega')
                dev[self.cons_f['recibio_devolucion']] = recibio
                if forzar_dev:
                    dev[self.cons_f['se_forzo_devolucion']] = "sí"
                    dev[self.cons_f['devolucion_forzada_por']] = forzada_por
                record['answers'][self.cons_f['grupo_equipos_devolucion']].append(dev)
        else:
            if not data.get('equipos'):
                self.LKFException(f"No se detecto información de equipos a devolver. Devolucion vacia!!!")

            moves_by_ids = {e['id_movimiento']:e for e in rec['grupo_equipos'] if e.get('id_movimiento')}
            return_by_move_id = {}
            for eq in data['equipos']:
                dev = {}
                if not eq['id_movimiento'] in list(moves_by_ids.keys()):
                    self.LKFException(f"ID de Movimiento {eq['id_movimiento']}, no encontrado o previamente devuelto")
                cantidad_pendiente = self.get_cantidad_pendiente(rec, eq, status)
                if cantidad_pendiente == 0:
                    #Ya se devolvieron todos los productos, marcar como devuelto en el grupo de equipos
                    for gq in record['answers'].get(self.cons_f['grupo_equipos'],[]):
                        if gq[self.cons_f['id_movimiento']] == eq['id_movimiento']:
                            #busca el registro del move_id en cuestion.
                            gq[self.cons_f['status_concesion_equipo']] = "devuelto"
                            gq[self.cons_f['cantidad_equipo_devuelto']]  = gq[self.cons_f['cantidad_equipo_concesion']]
                            gq[self.cons_f['cantidad_equipo_pendiente']]  = 0

                pendiente_by_move_id[eq['id_movimiento']] = pendiente_by_move_id.get(eq['id_movimiento'],0)
                cantidad_devuelta = eq['cantidad_devuelta']
                pendiente_by_move_id[eq['id_movimiento']] += cantidad_pendiente
                if not cantidad_devuelta:
                    self.LKFException(f"Debes de regresar al menos 1 porducto del equipo: {eq['id_movimiento']}. ")
                dev[self.cons_f['fecha_devolucion_concesion']]  = fecha
                dev[self.cons_f['id_movimiento_devolucion']]  = eq['id_movimiento']
                dev[self.cons_f['evidencia_entrega']] =  eq.get('evidencia',  eq.get('evidencia_entrega'))
                dev[self.cons_f['comentario_entrega']] = eq.get('comentario_entrega') or eq.get('comenario_entrega') or data.get('comentario_entrega', data.get('comentarios'))
                dev[self.cons_f['cantidad_devolucion']]  = cantidad_devuelta
                dev[self.cons_f['estatus_equipo']]  = self.status_equipo_dict[eq['state']]
                dev[self.cons_f['quien_entrega']] =  data.get('quien_entrega')
                dev[self.cons_f['quien_entrega_company']] =  data.get('quien_entrega_company', data.get('company'))
                dev[self.cons_f['entregado_por']] =  data.get('entregado_por')
                dev[self.cons_f['identificacion_entrega']] = data.get('identificacion_entrega')
                # Solo se marca cuando viene del boton "Forzar devolucion"; en una devolucion normal se omite.
                dev[self.cons_f['recibio_devolucion']] = recibio
                if forzar_dev:
                    dev[self.cons_f['se_forzo_devolucion']] = "sí"
                    dev[self.cons_f['devolucion_forzada_por']] = forzada_por
                record['answers'][self.cons_f['grupo_equipos_devolucion']].append(dev)

        # # status "se debe de calular que estatus tendra, ya sea abierta, parcial o total"
        status_concesion = 'abierto'
        # print('pendiente_by_move_id=',pendiente_by_move_id)
        for x in record['answers'].get(self.cons_f['grupo_equipos'],[]):
            move_id = x[self.cons_f['id_movimiento']]
            pendiente = pendiente_by_move_id.get(move_id)
            if pendiente:
                x[self.cons_f['cantidad_equipo_devuelto']]  = x[self.cons_f['cantidad_equipo_concesion']] - pendiente
                x[self.cons_f['cantidad_equipo_pendiente']]  = pendiente

        for x in record['answers'].get(self.cons_f['grupo_equipos'],[]):
            if x[self.cons_f['status_concesion_equipo']] != 'devuelto':
                status_concesion = 'abierto'
                break
            status_concesion = 'devuelto'
        if status_concesion == 'abierto':
            if record['answers'].get(self.cons_f['grupo_equipos_devolucion']) and \
                len(record['answers'][self.cons_f['grupo_equipos_devolucion']]) > 0:
                status_concesion = 'parcial'

        record['answers'][self.cons_f["status_concesion"]] = status_concesion
        return self.lkf_api.patch_record(record)

        # for key, value in data_articles.items():
        #     if  key == 'ubicacion_concesion' or key == 'area_concesion':
        #         if data_articles['ubicacion_concesion'] and not data_articles['area_concesion']:
        #             answers[self.cons_f['ubicacion_catalog_concesion']] = {self.mf['ubicacion']:data_articles['ubicacion_concesion']}
        #         elif data_articles['area_concesion'] and not data_articles['ubicacion_concesion']:
        #             answers[self.cons_f['ubicacion_catalog_concesion']] = {self.mf['nombre_area_salida']:data_articles['area_concesion']}
        #         elif data_articles['area_concesion'] and data_articles['ubicacion_concesion']:
        #             answers[self.cons_f['ubicacion_catalog_concesion']] = {self.mf['ubicacion']:data_articles['ubicacion_concesion'],
        #             self.mf['nombre_area_salida']:data_articles['area_concesion']}
        #     elif  key == 'persona_nombre_concesion':
        #         answers[self.cons_f['persona_catalog_concesion']] = { self.mf['nombre_guardia_apoyo'] : value}
        #     elif  key == 'caseta_concesion':
        #         answers[self.cons_f['area_catalog_concesion']] = { self.mf['nombre_area_salida']: value}
        #     elif  key == 'area_concesion':
        #         dic_prev = answers.get(self.cons_f['equipo_catalog_concesion'],{})
        #         dic_prev[self.cons_f['area_concesion']] = value
        #         answers[self.cons_f['equipo_catalog_concesion']] = dic_prev
        #     elif  key == 'equipo_concesion':
        #         dic_prev = answers.get(self.cons_f['equipo_catalog_concesion'],{})
        #         dic_prev[self.cons_f['equipo_concesion']] = value
        #         answers[self.cons_f['equipo_catalog_concesion']] = dic_prev
        #     elif  key == 'evidencia':
        #          answers[self.cons_f['evidencia']] = value
        #     else:
        #         answers.update({f"{self.cons_f[key]}":value})
        # if answers or folio:
        #     return self.lkf_api.patch_multi_record( answers = answers, form_id=self.CONCESSIONED_ARTICULOS, folios=[folio])
        # else:
        #     self.LKFException('No se mandarón parametros para actualizar')

    def update_article_lost(self, data_articles, folio):
        answers = {}
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        #---Define Answers
        date_entrega_perdido=""
        answers = {}
        for key, value in data_articles.items():
            if key == 'list_comments' or key == 'note_comments':
                answers.update({self.notes_fields['note_comments_group']:{-1:{f"{self.notes_fields[key]}": value}}})
            elif  key == 'tipo_articulo_perdido' or key == 'articulo_seleccion':
                if data_articles['tipo_articulo_perdido'] and not data_articles['articulo_seleccion']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                        self.perdidos_fields['tipo_articulo_perdido']: data_articles['tipo_articulo_perdido']
                        }
                elif data_articles['articulo_seleccion'] and not data_articles['tipo_articulo_perdido']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                        self.perdidos_fields['articulo_seleccion']: data_articles['articulo_seleccion']
                        }
                elif data_articles['articulo_seleccion'] and data_articles['tipo_articulo_perdido']:
                    answers[self.perdidos_fields['tipo_articulo_catalog']] = {
                    self.perdidos_fields['tipo_articulo_perdido']:data_articles['tipo_articulo_perdido'],
                    self.perdidos_fields['articulo_seleccion']:data_articles['articulo_seleccion']}
            elif  key == 'ubicacion_perdido' or key == 'area_perdido':
                if data_articles['ubicacion_perdido'] and not data_articles['area_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['ubicacion_perdido']:data_articles['ubicacion_perdido']}
                elif data_articles['area_perdido'] and not data_articles['ubicacion_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['area_perdido']:data_articles['area_perdido']}
                elif data_articles['area_perdido'] and data_articles['ubicacion_perdido']:
                    answers[self.perdidos_fields['ubicacion_catalog']] = {self.perdidos_fields['ubicacion_perdido']:data_articles['ubicacion_perdido'],
                    self.perdidos_fields['area_perdido']:data_articles['area_perdido']}
            elif key == 'quien_entrega_interno':
                answers[self.perdidos_fields['quien_entrega_catalog']] = {self.perdidos_fields['quien_entrega_interno']:value}
            elif key == 'locker_perdido':
                answers[self.perdidos_fields['locker_catalog']] = {self.perdidos_fields['locker_perdido']:value}
            elif key == 'estatus_perdido' and (value == 'donado' or value == 'entregado'):
                timezone = employee.get('cat_timezone', employee.get('timezone', 'America/Monterrey'))
                date_entrega_perdido =self.today_str(timezone, date_format='datetime')
                answers.update({
                    f"{self.perdidos_fields['date_entrega_perdido']}":date_entrega_perdido})
                answers.update({
                    f"{self.perdidos_fields['estatus_perdido']}":value})
            else:
                answers.update({f"{self.perdidos_fields[key]}":value})
        if answers or folio:
            res= self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_OBJETOS_PERDIDOS, folios=[folio])
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                res['json'].update({'date_entrega_perdido':date_entrega_perdido})
                return res
            else:
                return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_failure(self, data_failures, folio):
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        answers = {}
        falla_fecha_hora_solucion=""
        for key, value in data_failures.items():
            if key == 'falla_ubicacion' or key == 'falla_caseta':
                if data_failures['falla_ubicacion'] and not data_failures['falla_caseta']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_ubicacion']:data_failures['falla_ubicacion']}
                elif data_failures['falla_caseta'] and not data_failures['falla_ubicacion']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_caseta']:data_failures['falla_caseta']}
                elif data_failures['falla_caseta'] and data_failures['falla_ubicacion']:
                    answers[self.fallas_fields['falla_ubicacion_catalog']] = {self.fallas_fields['falla_ubicacion']:data_failures['falla_ubicacion'],
                    self.fallas_fields['falla_caseta']:data_failures['falla_caseta']}
            elif key == 'falla' or key== 'falla_objeto_afectado':
                answers[self.fallas_fields['falla_catalog']] = {self.fallas_fields['falla']:data_failures['falla'],
                self.fallas_fields['falla_subconcepto']:data_failures['falla_objeto_afectado']}
            elif key == 'falla_reporta_nombre':
                answers[self.fallas_fields['falla_reporta_catalog']] = {self.fallas_fields['falla_reporta_nombre']:value}
            elif key == 'falla_responsable_solucionar_nombre':
                answers[self.fallas_fields['falla_responsable_solucionar_catalog']] = {self.fallas_fields['falla_responsable_solucionar_nombre']:value}
            elif key == 'falla_estatus' and  value == 'resuelto':
                timezone = employee.get('cat_timezone', employee.get('timezone', 'America/Monterrey'))
                falla_fecha_hora_solucion =self.today_str(timezone, date_format='datetime')
                answers.update({
                    f"{self.fallas_fields['falla_fecha_hora_solucion']}":falla_fecha_hora_solucion})
                answers.update({
                    f"{self.fallas_fields['falla_estatus']}":value})
            elif key == 'falla_grupo_seguimiento':
                seg = data_failures.get('falla_grupo_seguimiento',[])
                if seg:
                    seg_list = []
                    for item in seg:
                        seg_list.append(
                            {
                                self.fallas_fields['falla_accion_realizada']:item.get('accion_correctiva_incidencia',''),
                                self.fallas_fields['falla_personas_involucradas']: item.get('incidencia_personas_involucradas',''),
                                self.fallas_fields['falla_evidencia_solucion']:item.get('incidencia_evidencia_solucion',''),
                                self.fallas_fields['falla_documento_solucion']: item.get('incidencia_documento_solucion',''),
                                self.fallas_fields['falla_fecha_seguimiento']:item.get('fecha_inicio_seg',''),
                                self.fallas_fields['falla_tiempo_transcurrido']:item.get('tiempo_transcurrido', '')
                            }
                        )
                    answers.update({self.fallas_fields['falla_grupo_seguimiento']:seg_list})
            else:
                answers.update({f"{self.fallas_fields[key]}":value})
        if answers or folio:
            res = self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_FALLAS, folios=[folio])
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                res['json'].update({'falla_fecha_hora_solucion':falla_fecha_hora_solucion})
                return res
            else:
                return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_failure_seguimiento(self, location=None, area=None, status=None, folio=None, falla_grupo_seguimiento=None):
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        failure_selected = self.get_list_fallas(location, area, folio=folio)
        if failure_selected:
            failure_selected = failure_selected[0]
        else:
            self.LKFException('No hay una falla registrada.')
        qr_code = failure_selected.get('_id')
        falla_nuevo_grupo = failure_selected.get('falla_grupo_seguimiento_formated', [])
        falla_nuevo_grupo_con_ids = []
        for falla in falla_nuevo_grupo:
            falla = {
                self.fallas_fields['falla_comentario_solucion']: falla.get('comentario'),
                self.fallas_fields['falla_folio_accion_correctiva']: falla.get('accion_correctiva'),
                self.fallas_fields['falla_evidencia_solucion']: falla.get('evidencia'),
                self.fallas_fields['falla_documento_solucion']: falla.get('documento'),
                self.fallas_fields['falla_inicio_seguimiento']: falla.get('fecha_inicio'),
                self.fallas_fields['falla_fin_seguimiento']: falla.get('fecha_fin'),
            }
            falla_nuevo_grupo_con_ids.append(falla)

        falla_seg = {
            "falla_estatus": status,
            "falla_fecha_hora": failure_selected.get('falla_fecha_hora', ''),
            "falla_reporta_nombre": failure_selected.get('falla_reporta_nombre', ''),
            "falla_ubicacion": failure_selected.get('falla_ubicacion', ''),
            "falla_caseta": failure_selected.get('falla_caseta', ''),
            "falla": failure_selected.get('falla', ''),
            "falla_objeto_afectado": failure_selected.get('falla_objeto_afectado', ''),
            "falla_comentarios": failure_selected.get('falla_comentarios', ''),
            "falla_evidencia": failure_selected.get('falla_evidencia', []),
            "falla_documento": failure_selected.get('falla_documento', []),
            "falla_responsable_solucionar_nombre": failure_selected.get('falla_responsable_solucionar_nombre', ''),
            "falla_grupo_seguimiento": falla_grupo_seguimiento,
        }

        answers = {}
        falla_fecha_hora_solucion = ''

        if status == 'resuelto':
            timezone = employee.get('cat_timezone', employee.get('timezone', 'America/Monterrey'))
            falla_fecha_hora_solucion =self.today_str(timezone, date_format='datetime')
            answers.update({
                f"{self.fallas_fields['falla_fecha_hora_solucion']}": falla_fecha_hora_solucion
            })

        for key, value in falla_seg.items():
            if key == 'falla_reporta_nombre':
                answers.update({
                    self.fallas_fields['falla_reporta_catalog']: {
                        self.fallas_fields['falla_reporta_nombre']: value
                    }
                })
            elif key == 'falla_ubicacion':
                answers.update({
                    self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID: {
                        self.fallas_fields['falla_ubicacion']: falla_seg.get('falla_ubicacion'),
                        self.fallas_fields['falla_caseta']: falla_seg.get('falla_caseta')
                    }
                })
            elif key == 'falla':
                answers.update({
                    self.LISTA_FALLAS_CAT_OBJ_ID: {
                        self.fallas_fields['falla']: falla_seg.get('falla'),
                        self.fallas_fields['falla_subconcepto']: falla_seg.get('falla_objeto_afectado')
                    }
                })
            elif key == 'falla_responsable_solucionar_nombre':
                answers.update({
                    self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID: {
                        self.fallas_fields['falla_responsable_solucionar_nombre']: value
                    }
                })
            elif key == 'falla_grupo_seguimiento':
                fallas_seguimiento = [falla_seg.get('falla_grupo_seguimiento',{})]
                if fallas_seguimiento:
                    list_fallas_seguimiento = []
                    for item in fallas_seguimiento:
                        falla_folio = item.get('falla_folio_accion_correctiva','')
                        falla_comentario = item.get('falla_comentario_solucion','')
                        falla_foto_evidencia = item.get('falla_evidencia_solucion','')
                        falla_documento = item.get('falla_documento_solucion','')
                        falla_inicio_incidencia = item.get('fechaInicioFallaCompleta','')
                        falla_fin_incidencia = item.get('fechaFinFallaCompleta','')
                        list_fallas_seguimiento.append({
                            self.fallas_fields['falla_folio_accion_correctiva']:falla_folio,
                            self.fallas_fields['falla_comentario_solucion']:falla_comentario,
                            self.fallas_fields['falla_evidencia_solucion']:falla_foto_evidencia,
                            self.fallas_fields['falla_documento_solucion']:falla_documento,
                            self.fallas_fields['falla_inicio_seguimiento']:falla_inicio_incidencia,
                            self.fallas_fields['falla_fin_seguimiento']:falla_fin_incidencia,
                        })
                    falla_nuevo_grupo_con_ids.append(list_fallas_seguimiento[0])
                    answers[self.fallas_fields['falla_grupo_seguimiento']] = falla_nuevo_grupo_con_ids
            else:
                answers.update({f"{self.fallas_fields[key]}":value})

        if answers or folio:
            metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_FALLAS)
            metadata.update(self.get_record_by_folio(folio, self.BITACORA_FALLAS, select_columns={'_id':1}, limit=1))

            metadata.update({
                    'properties': {
                        "device_properties":{
                            "system": "Addons",
                            "process":"Actualizacion de Falla",
                            "accion":'update_failure_seguimiento',
                            "folio": folio,
                            "archive": "fallas.py"
                        }
                    },
                    'answers': answers,
                    '_id': qr_code
                })
            print(simplejson.dumps(metadata, indent=3))
            res= self.net.patch_forms_answers(metadata)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                res['json'].update({'falla_fecha_hora_solucion':falla_fecha_hora_solucion})
                return res
            else:
                return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_incidence_seguimiento(self, folio, incidencia_grupo_seguimiento,estatus, location=None, area=None):
        """
        Actualiza el seguimiento de una incidencia existente.
        folio: Folio de la incidencia a actualizar.
        incidencia_grupo_seguimiento: Lista de diccionarios con los datos del seguimiento.
        """
        incidence_selected = self.get_list_incidences(location, area, folio=folio)
        if incidence_selected:
            incidence_selected = incidence_selected[0]
        else:
            self.LKFException('No hay una incidencia registrada.')
        qr_code = incidence_selected.get('_id')
        incidencia_nuevo_grupo = incidence_selected.get('seguimientos_incidencia', [])
        # incidencia_nuevo_grupo_con_ids = []
        # for incidencia in incidencia_nuevo_grupo:
        #     incidencia = {
        #         self.incidence_fields['accion_correctiva_incidencia']:incidencia.get('accion_correctiva_incidencia',""),
        #         self.incidence_fields['incidencia_personas_involucradas'] :incidencia.get('incidencia_personas_involucradas',""),
        #         self.incidence_fields['fecha_inicio_seg'] :incidencia.get('fecha_inicio_seg',""),
        #         self.incidence_fields['tiempo_transcurrido'] : incidencia.get('tiempo_transcurrido',""),
        #         self.incidence_fields['incidencia_documento_solucion'] :incidencia.get('incidencia_documento_solucion'),
        #         self.incidence_fields['incidencia_evidencia_solucion'] :incidencia.get('incidencia_evidencia_solucion')
        #         # self.incidence_fields['comentario_accion_correctiva_incidencia']: incidencia.get('comentario'),
        #         # self.incidence_fields['accion_correctiva_incidencia']: incidencia.get('accion_correctiva'),
        #         # self.incidence_fields['evidencia_accion_correctiva_incidencia']: incidencia.get('evidencia'),
        #         # self.incidence_fields['documento_accion_correctiva_incidencia']: incidencia.get('documento'),
        #         # self.incidence_fields['fecha_inicio_seg']: incidencia.get('fecha_inicio'),
        #         # self.incidence_fields['fecha_fin_accion_correctiva_incidencia']: incidencia.get('fecha_fin'),
        #     }
        #     incidencia_nuevo_grupo_con_ids.append(incidencia)
        incidencia_seg = {
            "reporta_incidencia": incidence_selected.get('reporta_incidencia', {}),
            "fecha_hora_incidencia": incidence_selected.get('fecha_hora_incidencia', ''),
            "ubicacion_incidencia": incidence_selected.get('ubicacion_incidencia', ''),
            "area_incidencia": incidence_selected.get('area_incidencia', ''),
            "tipo_incidencia": incidence_selected.get('tipo_incidencia', ''),
            "comentario_incidencia": incidence_selected.get('comentario_incidencia', ''),
            "tipo_dano_incidencia": incidence_selected.get('tipo_dano_incidencia', []),
            "dano_incidencia": incidence_selected.get('dano_incidencia', ''),
            "personas_involucradas_incidencia": incidence_selected.get('personas_involucradas_incidencia', []),
            "acciones_tomadas_incidencia": incidence_selected.get('acciones_tomadas_incidencia', []),
            "afectacion_patrimonial_incidencia" : incidence_selected.get('afectacion_patrimonial_incidencia', []),
            "evidencia_incidencia": incidence_selected.get('evidencia_incidencia', []),
            "documento_incidencia": incidence_selected.get('documento_incidencia', []),
            "prioridad_incidencia": incidence_selected.get('prioridad_incidencia', '').lower(),
            "notificacion_incidencia": incidence_selected.get('notificacion_incidencia', ''),
            "tags": incidence_selected.get('tags', []),
            "datos_deposito_incidencia": incidence_selected.get('datos_deposito_incidencia', []),
            "total_deposito_incidencia": incidence_selected.get('total_deposito_incidencia', []),
            "seguimientos_incidencia": incidencia_nuevo_grupo,
            "seguimientos_incidencia_nuevo": [incidencia_grupo_seguimiento],
            "categoria": incidence_selected.get("categoria", ''),
            "sub_categoria": incidence_selected.get("sub_categoria", ''),
            "incidencia": incidence_selected.get("incidencia") or incidence_selected.get("incidente") or '',
            "estatus": estatus or incidence_selected.get("estatus", '')
        }
        answers = {}
        for key, value in incidencia_seg.items():
            if key == 'categoria':
                answers.setdefault(self.incidence_fields['incidencia_catalog'], {}).update({
                    self.incidence_fields['categoria']: value
                })
            if key == 'sub_categoria':
                answers.setdefault(self.incidence_fields['incidencia_catalog'], {}).update({
                    self.incidence_fields['sub_categoria']: value
                })
            # La llave vive como 'incidencia' o 'incidente' según el caller; se aceptan ambas
            # y un valor vacío no pisa uno ya capturado por la otra llave.
            if key in ('incidencia', 'incidente'):
                catalog = answers.setdefault(self.incidence_fields['incidencia_catalog'], {})
                if value or not catalog.get(self.incidence_fields['incidencia']):
                    catalog[self.incidence_fields['incidencia']] = value
            if  key == 'ubicacion_incidencia' or key == 'area_incidencia':
                if incidencia_seg['ubicacion_incidencia'] and not incidencia_seg['area_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:incidencia_seg['ubicacion_incidencia']}
                elif incidencia_seg['area_incidencia'] and not incidencia_seg['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['area_incidencia']:incidencia_seg['area_incidencia']}
                elif incidencia_seg['area_incidencia'] and incidencia_seg['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:incidencia_seg['ubicacion_incidencia'],
                    self.incidence_fields['area_incidencia']:incidencia_seg['area_incidencia']}
            elif  key == 'reporta_incidencia':
                answers[self.incidence_fields['reporta_incidencia_catalog']] = {self.incidence_fields['reporta_incidencia']:value}
            elif key == 'personas_involucradas_incidencia':
                personas = incidencia_seg.get('personas_involucradas_incidencia',[])
                if personas:
                    personas_list = []
                    for c in personas:
                        personas_list.append(
                            {
                                self.incidence_fields['nombre_completo']:c.get('nombre_completo',""),
                                self.incidence_fields['puesto']:c.get('puesto',""),
                                self.incidence_fields['rol'] :c.get('rol',"").lower().replace(" ","_"),
                                self.incidence_fields['sexo'] :c.get('sexo',"").lower(),
                                self.incidence_fields['grupo_etario'] :c.get('grupo_etario',"").lower().replace(" ","_"),
                                self.incidence_fields['atencion_medica'] :c.get('atencion_medica',""),
                                self.incidence_fields['retenido'] :c.get('retenido',""),
                                self.incidence_fields['comentarios'] :c.get('comentarios',"")
                            }
                        )
                    answers.update({self.incidence_fields['personas_involucradas_incidencia']:personas_list})
            elif key == 'acciones_tomadas_incidencia':
                acciones = incidencia_seg.get('acciones_tomadas_incidencia',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.incidence_fields['acciones_tomadas']:c.get('acciones_tomadas', ''),
                                self.incidence_fields['llamo_a_policia'] :c.get('llamo_a_policia', ''),
                                self.incidence_fields['autoridad'] :c.get('autoridad', '').lower().replace(" ","_"),
                                self.incidence_fields['numero_folio_referencia'] :c.get('numero_folio_referencia', ''),
                                self.incidence_fields['responsable'] :c.get('responsable', '')
                            }
                        )
                    answers.update({self.incidence_fields['acciones_tomadas_incidencia']:acciones_list})
            elif key == 'seguimientos_incidencia' or key == 'seguimientos_incidencia_nuevo':
                seg = incidencia_seg.get(key,[])
                if seg:
                    seg_list = []
                    for c in seg:
                        seg_list.append(
                            {
                                self.incidence_fields['accion_correctiva_incidencia']:c.get('accion_correctiva_incidencia',""),
                                self.incidence_fields['incidencia_personas_involucradas'] :c.get('incidencia_personas_involucradas',""),
                                self.incidence_fields['fecha_inicio_seg'] : c.get('fecha_inicio_seg',""),
                                self.incidence_fields['tiempo_transcurrido'] : c.get('tiempo_transcurrido',""),
                                self.incidence_fields['incidencia_documento_solucion'] : c.get('incidencia_documento_solucion'),
                                self.incidence_fields['incidencia_evidencia_solucion'] : c.get('incidencia_evidencia_solucion')
                            }
                        )
                    if self.incidence_fields['seguimientos_incidencia'] in answers:
                        answers[self.incidence_fields['seguimientos_incidencia']].extend(seg_list)
                    else:
                        answers[self.incidence_fields['seguimientos_incidencia']] = seg_list
            elif key == 'afectacion_patrimonial_incidencia':
                ap = incidencia_seg.get('afectacion_patrimonial_incidencia',[])
                if ap:
                    ap_list = []
                    for c in ap:
                        ap_list.append(
                            {
                                self.incidence_fields['tipo_afectacion']:c.get('tipo_afectacion',"").lower().replace(" ","_"),
                                self.incidence_fields['monto_estimado'] :c.get('monto_estimado',""),
                                self.incidence_fields['descripcion_afectacion']:c.get('descripcion_afectacion',""),
                                self.incidence_fields['estatus_afectacion']:c.get('estatus_afectacion',"").lower().replace(" ", "_"),
                                self.incidence_fields['duracion_estimada'] :c.get('duracion_estimada',""),
                                self.incidence_fields['evidencia'] :c.get('evidencia'),
                                self.incidence_fields['documento'] :c.get('documento')
                            }
                        )
                    answers.update({self.incidence_fields['afectacion_patrimonial_incidencia']:ap_list})
            elif key == 'datos_deposito_incidencia':
                acciones = incidencia_seg.get('datos_deposito_incidencia',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.incidence_fields['tipo_deposito']:c.get('tipo_deposito','').lower().replace(" ","_"),
                                self.incidence_fields['cantidad'] :c.get('cantidad',''),
                                self.incidence_fields['origen'] :c.get('origen','')
                            }
                        )
                    answers.update({self.incidence_fields['datos_deposito_incidencia']:acciones_list})
            elif key == 'tags':
                tags = incidencia_seg.get('tags',[])
                if tags:
                    tag_list = []
                    for c in tags:
                        tag_list.append(
                            {
                                self.incidence_fields['tag']:c,
                            }
                        )
                    answers.update({self.incidence_fields['tags']:tag_list})
            elif key == 'prioridad_incidencia':
                answers[self.incidence_fields['prioridad_incidencia']] = f"{value}".lower()
            elif key == 'color_piel':
                answers[self.incidence_fields['color_piel']] = f"{value}".lower().replace(" ", "_")
            elif key == 'estatus':
                answers[self.incidence_fields['estatus']] = f"{value}".lower().replace(" ", "_")
            elif key in ('categoria', 'sub_categoria', 'incidencia', 'incidente'):
                # Ya se agregaron dentro del catálogo de incidencia arriba.
                pass
            else:
                answers.update({f"{self.incidence_fields[key]}":value})
        print("ANSWERS", simplejson.dumps(answers, indent=4))
        # print(err)
        if answers or folio:
            metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_INCIDENCIAS)
            metadata.update(self.get_record_by_folio(folio, self.BITACORA_INCIDENCIAS, select_columns={'_id':1}, limit=1))

            metadata.update({
                    'properties': {
                        "device_properties":{
                            "system": "Addons",
                            "process":"Actualizacion de Incidencia",
                            "accion":'update_incidence_seguimiento',
                            "folio": folio,
                            "archive": "incidencias.py"
                        }
                    },
                    'answers': answers,
                    '_id': qr_code
                })
            print(simplejson.dumps(metadata, indent=3))
            res= self.net.patch_forms_answers(metadata)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                return res
            else:
                return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_seg(self, folio, seguimientos ):
        # incidence_selected = self.get_list_incidences(location, area, folio=folio)
        answers={}
        if seguimientos:
            seg_list={}
            seg_list.update({
                    self.incidence_fields['accion_correctiva_incidencia']:seguimientos.get('accion_correctiva_incidencia',""),
                    self.incidence_fields['incidencia_personas_involucradas'] :seguimientos.get('incidencia_personas_involucradas',""),
                    self.incidence_fields['fecha_inicio_seg'] :seguimientos.get('fecha_inicio_seg',""),
                    self.incidence_fields['tiempo_transcurrido'] : seguimientos.get('tiempo_transcurrido',""),
                    self.incidence_fields['incidencia_documento_solucion'] :seguimientos.get('incidencia_documento_solucion'),
                    self.incidence_fields['incidencia_evidencia_solucion'] :seguimientos.get('incidencia_evidencia_solucion')
                })
            # answers.update({self.incidence_fields['seguimientos_incidencia']:seg_list})
            answers[self.incidence_fields['seguimientos_incidencia']][-1]=seg_list
        print("answers",simplejson.dumps(answers, indent=4))
        res = self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_INCIDENCIAS, record_id=['68ad4fe042ca0aff7cadfd0e'])
        print("response",res)
        return res

    def update_incidence(self, data_incidences, folio):
        '''
        Realiza una actualización sobre cualquier nota, actualizando imagenes, status etc
        '''
        answers = {}
        # answers[self.incidence_fields['estatus']]="abierto"
        for key, value in data_incidences.items():
            if key == 'categoria':
                answers.setdefault(self.incidence_fields['incidencia_catalog'], {}).update({
                    self.incidence_fields['categoria']:data_incidences['categoria']
                })
            if key == 'sub_categoria':
                answers.setdefault(self.incidence_fields['incidencia_catalog'], {}).update({
                    self.incidence_fields['sub_categoria']: data_incidences['sub_categoria']
                })
            # La llave vive como 'incidencia' o 'incidente' según el caller; se aceptan ambas
            # y un valor vacío no pisa uno ya capturado por la otra llave.
            if key in ('incidencia', 'incidente'):
                catalog = answers.setdefault(self.incidence_fields['incidencia_catalog'], {})
                if value or not catalog.get(self.incidence_fields['incidencia']):
                    catalog[self.incidence_fields['incidencia']] = value
            if  key == 'ubicacion_incidencia' or key == 'area_incidencia':
                if data_incidences['ubicacion_incidencia'] and not data_incidences['area_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:data_incidences['ubicacion_incidencia']}
                elif data_incidences['area_incidencia'] and not data_incidences['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['area_incidencia']:data_incidences['area_incidencia']}
                elif data_incidences['area_incidencia'] and data_incidences['ubicacion_incidencia']:
                    answers[self.incidence_fields['ubicacion_incidencia_catalog']] = {self.incidence_fields['ubicacion_incidencia']:data_incidences['ubicacion_incidencia'],
                    self.incidence_fields['area_incidencia']:data_incidences['area_incidencia']}
            elif  key == 'reporta_incidencia':
                answers[self.incidence_fields['reporta_incidencia_catalog']] = {self.incidence_fields['reporta_incidencia']:value}
            elif key == 'personas_involucradas_incidencia':
                personas = data_incidences.get('personas_involucradas_incidencia',[])
                if personas:
                    personas_list = []
                    for c in personas:
                        personas_list.append(
                            {
                                self.incidence_fields['nombre_completo']:c.get('nombre_completo',""),
                                self.incidence_fields['puesto']:c.get('puesto',""),
                                self.incidence_fields['rol'] :c.get('rol',"").lower().replace(" ","_"),
                                self.incidence_fields['sexo'] :c.get('sexo',"").lower(),
                                self.incidence_fields['grupo_etario'] :c.get('grupo_etario',"").lower().replace(" ","_"),
                                self.incidence_fields['atencion_medica'] :c.get('atencion_medica',""),
                                self.incidence_fields['retenido'] :c.get('retenido',""),
                                self.incidence_fields['comentarios'] :c.get('comentarios',"")
                            }
                        )
                    answers.update({self.incidence_fields['personas_involucradas_incidencia']:personas_list})
            elif key == 'acciones_tomadas_incidencia':
                acciones = data_incidences.get('acciones_tomadas_incidencia',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.incidence_fields['acciones_tomadas']:c.get('acciones_tomadas', ''),
                                self.incidence_fields['llamo_a_policia'] :c.get('llamo_a_policia', ''),
                                self.incidence_fields['autoridad'] :c.get('autoridad', '').lower().replace(" ","_"),
                                self.incidence_fields['numero_folio_referencia'] :c.get('numero_folio_referencia', ''),
                                self.incidence_fields['responsable'] :c.get('responsable', '')
                            }
                        )
                    answers.update({self.incidence_fields['acciones_tomadas_incidencia']:acciones_list})
            elif key == 'seguimientos_incidencia':
                seg = data_incidences.get('seguimientos_incidencia',[])
                if seg:
                    seg_list = []
                    for c in seg:
                        seg_list.append(
                            {
                                self.incidence_fields['accion_correctiva_incidencia']:c.get('accion_correctiva_incidencia',""),
                                self.incidence_fields['incidencia_personas_involucradas'] :c.get('incidencia_personas_involucradas',""),
                                self.incidence_fields['fecha_inicio_seg'] :c.get('fecha_inicio_seg',""),
                                self.incidence_fields['tiempo_transcurrido'] : c.get('tiempo_transcurrido',""),
                                self.incidence_fields['incidencia_documento_solucion'] :c.get('incidencia_documento_solucion'),
                                self.incidence_fields['incidencia_evidencia_solucion'] :c.get('incidencia_evidencia_solucion')
                            }
                        )
                    answers.update({self.incidence_fields['seguimientos_incidencia']:seg_list})
            elif key == 'afectacion_patrimonial_incidencia':
                ap = data_incidences.get('afectacion_patrimonial_incidencia',[])
                if ap:
                    ap_list = []
                    for c in ap:
                        ap_list.append(
                            {
                                self.incidence_fields['tipo_afectacion']:c.get('tipo_afectacion',"").lower().replace(" ","_"),
                                self.incidence_fields['monto_estimado'] :c.get('monto_estimado',""),
                                self.incidence_fields['descripcion_afectacion']:c.get('descripcion_afectacion',""),
                                self.incidence_fields['estatus_afectacion']:c.get('estatus_afectacion',"").lower().replace(" ", "_"),
                                self.incidence_fields['duracion_estimada'] :c.get('duracion_estimada',""),
                                self.incidence_fields['evidencia'] :c.get('evidencia'),
                                self.incidence_fields['documento'] :c.get('documento')
                            }
                        )
                    answers.update({self.incidence_fields['afectacion_patrimonial_incidencia']:ap_list})

            elif key == 'datos_deposito_incidencia':
                acciones = data_incidences.get('datos_deposito_incidencia',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.incidence_fields['tipo_deposito']:c.get('tipo_deposito','').lower().replace(" ","_"),
                                self.incidence_fields['cantidad'] :c.get('cantidad',''),
                                self.incidence_fields['origen'] :c.get('origen','')
                            }
                        )
                    answers.update({self.incidence_fields['datos_deposito_incidencia']:acciones_list})
            elif key == 'tags':
                tags = data_incidences.get('tags',[])
                if tags:
                    tag_list = []
                    for c in tags:
                        tag_list.append(
                            {
                                self.incidence_fields['tag']:c,
                            }
                        )
                    answers.update({self.incidence_fields['tags']:tag_list})
            elif key == 'prioridad_incidencia':
                answers[self.incidence_fields['prioridad_incidencia']] = f"{value}".lower()
            elif key == 'color_piel':
                answers[self.incidence_fields['color_piel']] = f"{value}".lower().replace(" ", "_")
            elif key == 'estatus':
                answers[self.incidence_fields['estatus']] = f"{value}".lower().replace(" ", "_")
            elif key in ('categoria', 'sub_categoria', 'incidencia', 'incidente'):
                # Ya se agregaron dentro del catálogo de incidencia arriba.
                pass
            else:
                answers.update({f"{self.incidence_fields[key]}":value})
        # print("incidencias answers", simplejson.dumps(answers, indent=4) )
        if answers or folio:
            metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_INCIDENCIAS)
            metadata.update(self.get_record_by_folio(folio, self.BITACORA_INCIDENCIAS, select_columns={'_id':1}, limit=1))
            metadata.update({
                    'properties': {
                        "device_properties":{
                            "system": "Addons",
                            "process":"Actualizacion de Incidencias",
                            "accion":'update_incidence',
                            "folio": folio,
                            "archive": "incidencias.py"
                        }
                    },
                    'answers': answers
                })
            return self.net.patch_forms_answers(metadata)
            # return self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_INCIDENCIAS, folios=[folio])
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_gafet_status(self, answers={}):
        if not answers:
            answers = self.answers

        status = None
        tipo_movimiento=None
        tipo_movimiento = answers.get(self.mf['tipo_registro'])
        res = {}
        location=""
        area=""
        if tipo_movimiento == "entrada":
            status = "En Uso"
        elif tipo_movimiento == 'salida':
            status = "Disponible"
        if status :
            gafete_id = answers[self.GAFETES_CAT_OBJ_ID][self.gafetes_fields['gafete_id']]
            locker_id = answers[self.LOCKERS_CAT_OBJ_ID][self.mf['locker_id']]
            if self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID in answers:
                if self.f['area'] in answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]:
                    area = answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID][self.f['area']]
                if self.f['location'] in answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]:
                    location = answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID][self.f['location']]

            gafete = self.get_gafetes(status=None, location=location, area=area, gafete_id=gafete_id)

            print("heloooo", gafete, gafete_id, status,tipo_movimiento)

            if len(gafete) > 0 :
                gafete = gafete[0]
                res = self.lkf_api.update_catalog_multi_record({self.mf['status_gafete']: status}, self.GAFETES_CAT_ID, record_id=[gafete['_id']])
            self.update_locker_status(tipo_movimiento, location, area, tipo_locker='Identificaciones', locker_id=locker_id)

        return res

    def flatten_roles(self, roles_raw):
        """
        Se aplana la estructura de roles (viene como [{ROL_CATALOG_OBJ_ID: {rol: 'Gerente'}}, ...])
        a una lista simple de strings (['Gerente', ...]) para el frontend.

        Nota: roles_raw ya pasó por format_cr/_labels, que aplana
        {ROL_CATALOG_OBJ_ID: {rol_field_id: valor}} a {'rol': valor}.
        """
        return [r.get('rol') for r in roles_raw if r.get('rol')]

    def update_guard_status(self, guard, this_user):
        attendance_images = self.get_attendance_images(this_user.get('user_id', self.unlist(this_user.get('usuario_id', 0000))))
        status_turn = 'Turno Cerrado'
        if this_user.get('status') == 'in':
            status_turn = 'Turno Abierto'

        this_user['start_turn_image'] = attendance_images.get('start_turn_image', [])
        this_user['end_turn_image'] = attendance_images.get('end_turn_image', [])
        this_user['status_turn'] = status_turn
        this_user['roles'] = self.flatten_roles(attendance_images.get('roles', []))

        return this_user

    def update_guards_checkin(self, data_guard, record_id, location, area, user_data={}, nombre_suplente="", foto_checkin=[], roles=[], geolocation=None):
        response = []
        #! Se edita el check-in existente: se respeta su zona horaria.
        timezone = self.get_record_timezone(record_id)
        now_datetime =self.today_str(timezone, date_format='datetime')
        checkin = self.check_in_out_employees(
            'in',
            now_datetime,
            checkin={},
            employee_list=data_guard,
            **{'employee_type': self.support_guard}
        )

        for idx, employee in enumerate(checkin.get(self.mf['guard_group'],[])):
            user_id = employee[self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID].get(self.mf['id_usuario'])

            validate_status = self.get_employee_checkin_status(user_id)
            not_allowed = [user_id for user_id, user_data in validate_status.items() if user_data.get('status') == 'in']
            if not_allowed:
                msg = f"El usuario con id {not_allowed}. Se encuentra actualmente registrado en una caseta."
                msg += f"Es necesario primero cerrar turno de cualquier caseta antes de querer entrar a una nueva."
                return self.LKFException({'msg': msg, "title": 'Advertencia'})

            answers = {}
            answers[self.mf['guard_group']] = {'-1': employee}

            asistencia_answers = {
                self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                    self.Location.f['location']: location,
                    self.Location.f['area']: area
                },
                self.f['tipo_guardia']: 'guardia_regular',
                self.checkin_fields['checkin_type']: 'iniciar_turno',
                self.f['image_checkin']: foto_checkin
            }
            if roles:
                asistencia_answers[self.f['grupo_roles']] = [
                            {
                                self.ROL_CATALOG_OBJ_ID: {
                                    self.f['rol']: rol
                                }
                            }
                            for rol in roles
                        ]

            if nombre_suplente:
                asistencia_answers.update({
                    self.f['tipo_guardia']: 'guardia_suplente',
                    self.f['nombre_guardia_suplente']: nombre_suplente
                })

            registro_de_asistencia = self.do_attendance(asistencia_answers, geolocation=geolocation)

            data = self.lkf_api.patch_multi_record( answers = answers, form_id=self.CHECKIN_CASETAS, record_id=[record_id])
            data.update({'registro_de_asistencia': 'Correcto'})
            response.append(data)
        return response

    def update_locker_status(self, tipo_movimiento, location, area, tipo_locker, locker_id):
        res = {}
        if tipo_movimiento == "entrada":
            status = "En Uso"
        elif tipo_movimiento == 'salida':
            status = "Disponible"

        locker = self.get_lockers(status=None, location=location, area=area, tipo_locker=tipo_locker, locker_id=locker_id)
        if len(locker) > 0 :
            locker = locker[0]
            res = self.lkf_api.update_catalog_multi_record({self.mf['status_locker']: status}, self.LOCKERS_CAT_ID, record_id=[locker['_id']])
        return res

    def update_notes(self, data_notes, folio):
        '''
            Realiza una actualización sobre cualquier nota, actualizando imagenes, status etc
        '''
        answers = {}
        #----Assign Value
        for key, value in data_notes.items():
            if not value:
                continue
            if key == 'list_comments' or key == 'note_comments':
                answers.update({self.notes_fields['note_comments_group']:{-1:{f"{self.notes_fields[key]}": value}}})
            elif  key == 'note_booth':
                answers[self.notes_fields['note_catalog_booth']] = {self.notes_fields['note_booth']:value}
            elif  key == 'note_guard':
                answers[self.notes_fields['note_catalog_guard']] = {self.notes_fields['note_guard']:value}
            else:
                answers.update({f"{self.notes_fields[key]}":value})
        #----Assign Time
        if data_notes.get('note_status','') == 'cerrado':
            employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
            timezone = employee.get('cat_timezone', employee.get('timezone', 'America/Monterrey'))
            fecha_hora_str =self.today_str(timezone, date_format='datetime')
            answers.update({
                f"{self.notes_fields['note_close_date']}":fecha_hora_str,
                self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID :{
                    self.employee_fields['worker_name_b']:employee['worker_name'],
                    }
                }
                )

        if answers or folio:
            return self.lkf_api.patch_multi_record( answers = answers, form_id=self.ACCESOS_NOTAS, folios=[folio])
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_delete_suplente(self, nombre_suplente=""):
        answers = {}
        user_id = self.user.get('user_id')
        user_status = self.get_employee_checkin_status(user_id, as_shift=True,  available=False)
        if nombre_suplente:
            answers[self.checkin_fields['nombre_suplente']] = nombre_suplente
        folio = user_status.get(user_id, {}).get('folio')
        if answers or folio:
            return self.lkf_api.patch_multi_record( answers = answers, form_id=self.CHECKIN_CASETAS, folios=[folio])

    def update_bitacora_entrada(self, data, record_id=None, folio=None):
        '''
            Realiza una actualización sobre cualquier nota, actualizando imagenes, status etc
        '''
        answers = {}
        action = data.get('action', 'create')
        equipos = data.get('equipos', data.get('equipo'))
        if equipos:
            tipo = equipos.get('tipo','').lower().replace(' ', '_')
            nombre = equipos.get('nombre','')
            marca = equipos.get('marca','')
            modelo = equipos.get('modelo','')
            color = equipos.get('color','')
            serie = equipos.get('serie','')
            ans = {
                self.mf['tipo_equipo']:tipo,
                self.mf['nombre_articulo']:nombre,
                self.mf['marca_articulo']:marca,
                self.mf['modelo_articulo']:modelo,
                self.mf['color_articulo']:color,
                self.mf['numero_serie']:serie,
            }
            if action == 'create':
                answers[self.mf['grupo_equipos']]  = {-1: ans }
            elif action == 'edit':
                answers[self.mf['grupo_equipos']]  = {data.get('set_number',0): ans }

        vehiculos = data.get('vehiculo',[])
        if vehiculos:
            tipo = vehiculos.get('tipo', vehiculos.get('tipo',''))
            marca = vehiculos.get('marca','')
            modelo = vehiculos.get('modelo','')
            estado = vehiculos.get('estado','')
            placas = vehiculos.get('placas',vehiculos.get('placas_vehiculo',''))
            color = vehiculos.get('color',vehiculos.get('color_vehiculo',''))
            ans = {
                    self.TIPO_DE_VEHICULO_OBJ_ID:{
                        self.mf['tipo_vehiculo']:tipo,
                        self.mf['marca_vehiculo']:marca,
                        self.mf['modelo_vehiculo']:modelo,
                    },
                    self.ESTADO_OBJ_ID:{
                        self.mf['nombre_estado']:estado,
                    },
                    self.mf['placas_vehiculo']:placas,
                    self.mf['color_vehiculo']:color,
                    }
            if action == 'create':
                answers[self.mf['grupo_vehiculos']]  = {-1: ans }
            elif action == 'edit':
                answers[self.mf['grupo_vehiculos']]  = {data.get('set_number',0): ans }
        #TODO UPDATE GAFET

        if not record_id and not folio:
            self.LKFException({'msg':'Se requiere el folio o el id del registro a editar'})
        if record_id:
            res =  self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_ACCESOS, record_id=[record_id,])
        elif folio:
             res = self.lkf_api.patch_multi_record( answers = answers, form_id=self.BITACORA_ACCESOS, folios=[folio,])
        else:
            self.LKFException({'msg':'Faltan datos para acutalizar pase de entrada'})
        return res

    def update_pass(self, access_pass,folio=None):
        pass_selected= self.get_detail_access_pass(qr_code=folio, get_answers=True)
        qr_code= folio
        _folio= pass_selected.get("folio")

        answers={}
        acompanantes_a_actualizar = []
        #---grupo_vehiculos/grupo_equipos se reemplazan completos via $set directo a
        #   Mongo (no via patch_multi_record, que solo permite agregar/editar por
        #   posicion): lo que mande el front sustituye el grupo repetitivo entero,
        #   incluyendo vaciarlo si mandan una lista vacia.
        replace_groups = {}
        for key, value in access_pass.items():
            if not self.pase_entrada_fields.get(key):
                continue
            if key == 'grupo_acompanantes':
                # patch_multi_record solo permite mezclar por posicion, una a la vez
                # (los indices negativos siempre se interpretan como "agregar nuevo").
                # Cuando 2+ acompanantes cambian en el mismo guardado, la API de
                # LinkaForm truena (400 generico, code 12) al reemplazar mas de una
                # posicion del grupo en la misma llamada. Igual que al crear el grupo
                # (linea ~3200) y que grupo_vehiculos/grupo_equipos mas abajo, se
                # reconstruye y reemplaza el grupo completo directo en Mongo via
                # replace_groups en vez de mandarlo por patch_multi_record.
                stored_acompanantes = pass_selected.get('acompanantes_grupo') or []
                posicion_por_qr = {
                    a.get('qr_code'): idx
                    for idx, a in enumerate(stored_acompanantes)
                    if a.get('qr_code')
                }
                cambios_por_qr = {}
                for acompanante in value:
                    qr_code_acomp = acompanante.get('qr_code', '')
                    posicion = posicion_por_qr.get(qr_code_acomp)
                    if posicion is None:
                        continue
                    previo = stored_acompanantes[posicion]
                    #---Lo que manda el titular se cargo al abrir la pagina; si el
                    #   acompanante completo su pase despues, viene vacio. Un valor
                    #   vacio no borra lo que el acompanante ya guardo.
                    nombre = acompanante.get('nombre') or previo.get('nombre_acompanante', '')
                    email = acompanante.get('email') or previo.get('email_acompanante', '')
                    telefono = acompanante.get('telefono') or previo.get('telefono_acompanante', '')
                    foto = acompanante.get('foto') or []
                    hay_cambio = (
                        nombre != previo.get('nombre_acompanante', '')
                        or email != previo.get('email_acompanante', '')
                        or telefono != previo.get('telefono_acompanante', '')
                    )
                    if hay_cambio:
                        cambios_por_qr[qr_code_acomp] = {'nombre': nombre, 'email': email, 'telefono': telefono}
                    if hay_cambio or (foto and foto != previo.get('foto')):
                        acompanantes_a_actualizar.append({
                            'qr_code': qr_code_acomp,
                            'nombre': nombre,
                            'email': email,
                            'telefono': telefono,
                            'foto': foto,
                        })
                if cambios_por_qr:
                    nuevo_grupo_acompanantes = []
                    for previo in stored_acompanantes:
                        cambio = cambios_por_qr.get(previo.get('qr_code', ''))
                        nuevo_grupo_acompanantes.append({
                            self.pase_entrada_fields['nombre_acompanante']: cambio['nombre'] if cambio else previo.get('nombre_acompanante', ''),
                            self.pase_entrada_fields['email_acompanante']: cambio['email'] if cambio else previo.get('email_acompanante', ''),
                            self.pase_entrada_fields['telefono_acompanante']: cambio['telefono'] if cambio else previo.get('telefono_acompanante', ''),
                            self.pase_entrada_fields['url_hijo']: previo.get('url_hijo', ''),
                        })
                    replace_groups[self.pase_entrada_fields['acompanantes_grupo']] = nuevo_grupo_acompanantes
                continue
            if key == 'grupo_vehiculos':
                replace_groups[self.mf['grupo_vehiculos']] = self._answers_vehiculos_pase(value)
            elif key == 'grupo_equipos':
                replace_groups[self.mf['grupo_equipos']] = self._answers_equipos_pase(value)
            elif key == 'visita_a':
                for index, item in enumerate(access_pass.get('visita_a',[])):
                    answers[self.mf['grupo_visitados']] = answers.get(self.mf['grupo_visitados'],{})
                    answers[self.mf['grupo_visitados']][(index+1)*-1] =self.catalog_visita_a_pases(item)
            elif key == 'status_pase':
                answers.update({f"{self.pase_entrada_fields[key]}":value.lower()})
            elif key == 'archivo_invitacion':
                answers.update({f"{self.pase_entrada_fields[key]}": value})
            elif key == "google_wallet_pass_url":
                answers.update({f"{self.pase_entrada_fields[key]}": value})
            elif key == "apple_wallet_pass":
                answers.update({f"{self.pase_entrada_fields[key]}": value})
            elif key == "pdf_to_img":
                answers.update({f"{self.pase_entrada_fields[key]}": value})
            elif key == 'favoritos':
                answers.update({f"{self.pase_entrada_fields[key]}": [value]})
            elif key == 'conservar_datos_por':
                answers.update({f"{self.pase_entrada_fields[key]}": value.replace(" ", "_")})
            elif key =='permisos_certificaciones':
                answers[self.mf['permisos_certificaciones_evidencias']] = {}
                for index, item in enumerate(value):
                    obj = {
                        self.mf['nombre_del_permiso']: item.get('nombre_del_permiso', ''),
                        self.mf['evidencia_documento_permiso']: item.get('documento', []),
                        self.mf['evidencia_fotografia_permiso']: item.get('foto', []),
                    }
                    answers[self.mf['permisos_certificaciones_evidencias']][(index+1)*-1] = obj
            # elif key == 'acompanantes':
            #     answers[self.pase_entrada_fields['acompanantes_grupo']] = {}
            #     for index, item in enumerate(value):
            #         nombre = item.get('nombre', '')
            #         email = item.get('email', '')
            #         telefono = item.get('telefono', '')
            #         foto = item.get('foto', [])
            #         obj = {
            #             self.pase_entrada_fields['nombre_acompanante']: nombre,
            #             self.pase_entrada_fields['email_acompanante']: email,
            #             self.pase_entrada_fields['telefono_acompanante']: telefono,
            #             self.pase_entrada_fields['foto_acompanante']: foto,
            #         }
            #         answers[self.pase_entrada_fields['acompanantes_grupo']][(index + 1) * -1] = obj
            elif key == 'firma_reglas_de_acceso':
                #---El campo es tipo "images" (multi_selection), la plataforma espera
                #   siempre una lista aunque sea una sola firma.
                if value:
                    firma_value = value if isinstance(value, list) else [value]
                    answers.update({self.pase_entrada_fields[key]: firma_value})
            else:
                if value:
                    answers.update({f"{self.pase_entrada_fields[key]}":value})
        employee = getattr(self,'employee', None)
        if not employee:
            employee = self.get_employee_data(user_id=self.user.get('user_id'), get_one=True)
        if not employee:
            employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        if answers or replace_groups:
            new_answers = deepcopy(pass_selected['answers'])
            new_answers.update(answers)
            new_answers.update(replace_groups)
            #---habilitar_fotografia/identificacion pueden venir en este update o ya
            #   estar guardados de antes; si nunca se decidieron (None) gana la config.
            habilitar_context = {
                'habilitar_fotografia': new_answers.get(self.pase_entrada_fields['habilitar_fotografia']),
                'habilitar_identificacion': new_answers.get(self.pase_entrada_fields['habilitar_identificacion']),
            }
            requerimientos = self.get_requerimientos_pase(new_answers, access_pass=habilitar_context)
            # Si viene con estatus cancelado se salta la funcion de asignar estatus
            status_field = self.pase_entrada_fields['status_pase']
            #---Pase con auto activacion: ver _status_auto_activacion (activo sin
            #   foto/identificacion, hijo solo con nombre, vencido gana).
            status_auto = self._status_auto_activacion(new_answers, requerimientos=requerimientos)
            if answers.get(status_field) == 'cancelado':
                status = 'cancelado'
            elif status_auto:
                status = status_auto
            else:
                status = self.access_pass_set_status(new_answers, requerimientos=requerimientos)
            #---Editar un pase activo (agregar equipo, vehiculo, etc.) no lo regresa a
            #   proceso: ya se valido al activarse. Solo la fecha lo puede vencer.
            estatus_previo = str(self.unlist(pass_selected['answers'].get(status_field)) or '').strip().lower()
            if estatus_previo == 'activo' and status == 'proceso':
                status = 'activo'
            answers[status_field] = status

            print("DEBUG UPDATE_PASS payload a enviar:", answers)
            res= self.lkf_api.patch_multi_record( answers = answers, form_id=self.PASE_ENTRADA, record_id=[qr_code])
            print("DEBUG UPDATE_PASS respuesta patch_multi_record:", res)
            if res.get('status_code') == 201 or res.get('status_code') == 202 and folio:
                if replace_groups:
                    self.cr.update_one(
                        {'_id': ObjectId(qr_code), 'form_id': self.PASE_ENTRADA, 'deleted_at': {'$exists': False}},
                        {'$set': {f'answers.{field_id}': grupo for field_id, grupo in replace_groups.items()}}
                    )
                if acompanantes_a_actualizar:
                    self._patch_acompanantes_pases(acompanantes_a_actualizar,
                        requerimientos=requerimientos)
                pdf = getattr(self, 'pdf', self.lkf_api.get_pdf_record(qr_code, name_pdf='Pase de Entrada', send_url=True))
                res['json'].update({'qr_pase':pass_selected.get("qr_pase")})
                res['json'].update({'telefono':pass_selected.get("telefono")})
                res['json'].update({'enviar_a':pass_selected.get("nombre")})
                #TODO pregutnar a Paco porque aqui usa el nombre del empeado con el user.get('email')
                #en vez de la persona seleccionada como vista....
                res['json'].update({'enviar_de':employee.get('worker_name')})
                res['json'].update({'enviar_de_correo':employee.get('email')})
                res['json'].update({'ubicacion':pass_selected.get('ubicacion')})
                res['json'].update({'fecha_desde':pass_selected.get('fecha_de_expedicion')})
                res['json'].update({'fecha_hasta':pass_selected.get('fecha_de_caducidad')})
                res['json'].update({'asunto':pass_selected.get('tema_cita')})
                res['json'].update({'descripcion':pass_selected.get('descripcion')})
                res['json'].update({'pdf': pdf})
                return res
            else:
                return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def _patch_acompanantes_pases(self, acompanantes_a_actualizar, requerimientos=None):
        status_field = self.pase_entrada_fields['status_pase']
        for item in acompanantes_a_actualizar:
            #---Solo lo que trae valor: un dato vacio (cargado antes de que el
            #   acompanante completara su pase) no borra lo que ya guardo.
            child_answers = {
                field_id: valor for field_id, valor in (
                    (self.mf['nombre_pase'], item.get('nombre')),
                    (self.pase_entrada_fields['email'], item.get('email')),
                    (self.mf['telefono_pase'], item.get('telefono')),
                    (self.pase_entrada_fields['walkin_fotografia'], item.get('foto')),
                ) if valor
            }
            if not child_answers:
                continue
            #---Ya con los datos del acompanante se revisa si su pase puede activarse
            try:
                registro = self.cr.find_one({'_id': ObjectId(item['qr_code'])}) or {}
                child_stored = registro.get('answers') or {}
                if child_stored and child_stored.get(status_field) != 'cancelado':
                    new_child_answers = deepcopy(child_stored)
                    new_child_answers.update(child_answers)
                    status = self._status_auto_activacion(
                        new_child_answers, requerimientos=requerimientos
                    ) or self.access_pass_set_status(new_child_answers, requerimientos=requerimientos)
                    #---Igual que el titular en update_pass: un pase activo no regresa
                    #   a proceso por editarlo; solo la fecha lo puede vencer.
                    if child_stored.get(status_field) == 'activo' and status == 'proceso':
                        status = 'activo'
                    child_answers[status_field] = status
            except Exception as e:
                print(f"Error calculando status del pase de acompañante {item.get('qr_code')}: {e}")
            try:
                self.lkf_api.patch_multi_record(answers=child_answers, form_id=self.PASE_ENTRADA, record_id=[item['qr_code']])
            except Exception as e:
                print(f"Error actualizando pase de acompañante {item.get('qr_code')}: {e}")

    def update_pass_img(self, qr_code=None):
        self.pdf = getattr(self, 'pdf', self.lkf_api.get_pdf_record(qr_code, name_pdf='Pase de Entrada', send_url=True))
        pdf_url = self.pdf.get('json', {}).get('download_url')
        if not pdf_url:
            print('No se pudo obtener el download_url del PDF:', self.pdf)
            if self.pdf.get('status_code') == 404:
                self.LKFException({'title': 'Error', 'msg': 'El pase ya no existe o fue eliminado.'})
            return False
        id_forma = self.PASE_ENTRADA
        id_campo_pdf_to_img = self.pase_entrada_fields['pdf_to_img']
        pass_img_url = self.upload_pdf_as_image(id_forma, id_campo_pdf_to_img, pdf_url)
        if pass_img_url.get('error'):
            print('No se pudo convertir el PDF a imagen:', pass_img_url)
            return False
        pass_img_file_name = pass_img_url.get('file_name')
        pass_img_file_url = pass_img_url.get('file_url')
        return [{'file_name': pass_img_file_name, 'file_url': pass_img_file_url}]

    def _grupo_acompanantes_editado(self, answers, recibidos, parent_id):
        """ Grupo de acompañantes del titular al editarlo (update_full_pass).
        Los que ya tienen pase (su qr_code es el final de url_hijo) se conservan
        con los datos que mande el front; solo los que no tienen pase se crean.
        Regresa (grupo, por_actualizar): grupo es None si no hay grupo guardado
        ni acompañantes que crear (el update sigue como antes); por_actualizar
        son los pases de acompañantes en proceso cuyos datos cambiaron, para
        _patch_acompanantes_pases. """
        campo_grupo = self.pase_entrada_fields['acompanantes_grupo']
        campo_url = self.pase_entrada_fields['url_hijo']
        campos_datos = {
            'nombre': self.pase_entrada_fields['nombre_acompanante'],
            'email': self.pase_entrada_fields['email_acompanante'],
            'telefono': self.pase_entrada_fields['telefono_acompanante'],
        }
        qr_de = lambda fila: (fila.get(campo_url) or '').rstrip('/').rsplit('/', 1)[-1]

        guardado = []
        if parent_id and ObjectId.is_valid(str(parent_id)):
            registro = self.cr.find_one(
                {'_id': ObjectId(str(parent_id))}, {f"answers.{campo_grupo}": 1}) or {}
            guardado = registro.get('answers', {}).get(campo_grupo) or []
        qrs_guardados = {qr_de(fila) for fila in guardado} - {''}

        recibidos_por_qr = {}
        nuevos = []
        for acompanante in recibidos:
            qr = acompanante.get('qr_code') or acompanante.get('id') or ''
            if qr in qrs_guardados:
                recibidos_por_qr[qr] = acompanante
            else:
                nuevos.append(acompanante)

        if not guardado and not nuevos:
            return None, []

        grupo = []
        por_actualizar = []
        for fila in guardado:
            fila = dict(fila)
            qr = qr_de(fila)
            acompanante = recibidos_por_qr.get(qr)
            # Solo los que siguen en proceso se editan, en el grupo y en su pase:
            # así los dos quedan con los mismos datos.
            pase = self._pase_acompanante(qr) if acompanante else {}
            if pase.get(self.pase_entrada_fields['status_pase']) == 'proceso':
                cambio = False
                for llave, campo in campos_datos.items():
                    if llave in acompanante and (acompanante.get(llave) or '') != (fila.get(campo) or ''):
                        fila[campo] = acompanante.get(llave) or ''
                        cambio = True
                item = self._acompanante_por_actualizar(qr, fila, acompanante, pase, cambio)
                if item:
                    por_actualizar.append(item)
            grupo.append(fila)

        if nuevos and parent_id:
            grupo += self.create_multiple_pass_threads(answers, nuevos, parent_id)
            # create_multiple_pass_threads deja en el titular solo los nuevos; se
            # guarda el grupo completo por si el PATCH de abajo no llega a aplicarse.
            self.cr.update_one(
                {'_id': ObjectId(str(parent_id))},
                {'$set': {f"answers.{campo_grupo}": grupo}}
            )
        return grupo, por_actualizar

    # Campos de la visita que los acompañantes heredan del titular al editarlo.
    CAMPOS_VISITA_ACOMPANANTES = (
        'tipo_visita_pase', 'fecha_desde_visita', 'fecha_desde_hasta', 'hora_entrada_pase',
        'config_dia_de_acceso', 'config_dias_acceso', 'config_limitar_acceso',
    )

    def _heredar_visita_acompanantes(self, parent_id, answers):
        """ Al editar el titular, sus acompañantes en proceso o activos toman sus
        fechas y limites de acceso. Sus demas datos (nombre, contacto, foto,
        estatus) no se tocan. Solo se parchan los pases donde algo cambio. """
        campos = [self.pase_entrada_fields[k] for k in self.CAMPOS_VISITA_ACOMPANANTES
                  if self.pase_entrada_fields[k] in answers]
        if not campos or not parent_id or not ObjectId.is_valid(str(parent_id)):
            return
        campo_grupo = self.pase_entrada_fields['acompanantes_grupo']
        campo_url = self.pase_entrada_fields['url_hijo']
        campo_status = self.pase_entrada_fields['status_pase']
        titular = self.cr.find_one(
            {'_id': ObjectId(str(parent_id))}, {f"answers.{campo_grupo}": 1}) or {}
        grupo = titular.get('answers', {}).get(campo_grupo) or []
        qrs = [(f.get(campo_url) or '').rstrip('/').rsplit('/', 1)[-1] for f in grupo]
        qrs = [ObjectId(qr) for qr in qrs if ObjectId.is_valid(qr)]
        if not qrs:
            return
        projection = {f"answers.{c}": 1 for c in campos + [campo_status]}
        for pase in self.cr.find({'_id': {'$in': qrs}, 'deleted_at': {'$exists': False}}, projection):
            guardado = pase.get('answers') or {}
            if guardado.get(campo_status) not in ('proceso', 'activo'):
                continue
            cambios = {c: answers[c] for c in campos if guardado.get(c) != answers[c]}
            if not cambios:
                continue
            try:
                self.lkf_api.patch_multi_record(answers=cambios, form_id=self.PASE_ENTRADA, record_id=[str(pase['_id'])])
            except Exception as e:
                print(f"Error heredando la visita al pase de acompañante {pase['_id']}: {e}")

    def _pase_acompanante(self, qr):
        """ Estatus y foto guardados del pase de un acompañante (answers). """
        if not ObjectId.is_valid(qr):
            return {}
        campo_status = self.pase_entrada_fields['status_pase']
        campo_foto = self.pase_entrada_fields['walkin_fotografia']
        pase = self.cr.find_one(
            {'_id': ObjectId(qr), 'deleted_at': {'$exists': False}},
            {f"answers.{campo_status}": 1, f"answers.{campo_foto}": 1}) or {}
        return pase.get('answers') or {}

    def _acompanante_por_actualizar(self, qr, fila, acompanante, pase, cambio_datos):
        """ Datos para _patch_acompanantes_pases si cambió el nombre/email/teléfono
        o la foto del acompañante. La foto solo se toca si el front la manda; si
        no, se conserva la que ya tiene su pase. """
        foto_guardada = pase.get(self.pase_entrada_fields['walkin_fotografia']) or []
        foto = (self._archivos_pase(acompanante.get('foto')) or []) if 'foto' in acompanante else foto_guardada
        if not cambio_datos and (foto or None) == (foto_guardada or None):
            return None
        return {
            'qr_code': qr,
            'nombre': fila.get(self.pase_entrada_fields['nombre_acompanante'], ''),
            'email': fila.get(self.pase_entrada_fields['email_acompanante'], ''),
            'telefono': fila.get(self.pase_entrada_fields['telefono_acompanante'], ''),
            'foto': foto,
        }

    def update_full_pass(self, access_pass,folio=None, qr_code=None, location=None):
        answers = {}
        perfil_pase = access_pass.get('perfil_pase', 'Visita General')
        user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
        this_user = self.get_employee_data(user_id=self.user.get('user_id'), get_one=True)
        this_user_name = this_user.get('worker_name', '')
        timezone = user_data.get('timezone','America/Monterrey')
        now_datetime =self.today_str(timezone, date_format='datetime')
        answers[self.mf['grupo_visitados']] = []
        employee = self.get_employee_data(email=self.user.get('email'), get_one=True)
        nombre_visita_a = employee.get('worker_name')

        # answers[self.UBICACIONES_CAT_OBJ_ID] = {}
        # answers[self.UBICACIONES_CAT_OBJ_ID][self.f['location']] = location
        answers[self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID] = {}
        answers[self.CONFIG_PERFILES_OBJ_ID] = {}
        answers[self.VISITA_AUTORIZADA_CAT_OBJ_ID] = {}
        # answers[self.pase_entrada_fields['qr_pase']] = []
        for key, value in access_pass.items():
            if key == 'grupo_vehiculos':
                vehiculos = access_pass.get('grupo_vehiculos',[])
                if vehiculos:
                    list_vehiculos = []
                    for item in vehiculos:
                        tipo = item.get('tipo_vehiculo', item.get('tipo', ''))
                        marca = item.get('marca_vehiculo', item.get('marca', ''))
                        modelo = item.get('modelo_vehiculo', item.get('modelo', ''))
                        estado = item.get('state', item.get('estado', ''))
                        placas = item.get('placas_vehiculo', item.get('placas', ''))
                        color = item.get('color_vehiculo', item.get('color', ''))
                        list_vehiculos.append({
                            self.TIPO_DE_VEHICULO_OBJ_ID:{
                                self.mf['tipo_vehiculo']:tipo,
                                self.mf['marca_vehiculo']:marca,
                                self.mf['modelo_vehiculo']:modelo,
                            },
                            self.ESTADO_OBJ_ID:{
                                self.mf['nombre_estado']:estado,
                            },
                            self.mf['placas_vehiculo']:placas,
                            self.mf['color_vehiculo']:color,
                        })
                    answers[self.mf['grupo_vehiculos']] = list_vehiculos
            elif key == 'grupo_equipos':
                equipos = access_pass.get('grupo_equipos',[])
                if equipos:
                    list_equipos = []
                    for item in equipos:
                        tipo = item.get('tipo_equipo', item.get('tipo', ''))
                        nombre = item.get('nombre_articulo', item.get('nombre', ''))
                        marca = item.get('marca_articulo', item.get('marca', ''))
                        modelo = item.get('modelo_articulo', item.get('modelo', ''))
                        color = item.get('color_articulo', item.get('color', ''))
                        serie = item.get('numero_serie', item.get('serie', ''))
                        list_equipos.append({
                            **self._tipo_equipo_pase(tipo),
                            self.mf['nombre_articulo']:nombre,
                            self.mf['marca_articulo']:marca,
                            self.mf['modelo_articulo']:modelo,
                            self.mf['color_articulo']:color,
                            self.mf['numero_serie']:serie,
                        })
                    answers[self.mf['grupo_equipos']] = list_equipos
            elif key == 'grupo_instrucciones_pase':
                acciones = access_pass.get('grupo_instrucciones_pase',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.pase_entrada_fields['tipo_comentario']:c.get('tipo_comentario'),
                                self.pase_entrada_fields['comentario_pase'] :c.get('comentario_pase')
                            }
                        )
                    answers.update({self.pase_entrada_fields['grupo_instrucciones_pase']:acciones_list})
            elif key == 'grupo_areas_acceso':
                acciones = access_pass.get('grupo_areas_acceso',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID : {
                                    self.pase_entrada_fields['nombre_area']:c.get('nombre_area')
                                } ,
                                self.pase_entrada_fields['commentario_area'] :c.get('commentario_area')
                            }
                        )
                    answers.update({self.pase_entrada_fields['grupo_areas_acceso']:acciones_list})
            elif key == 'autorizado_por':
                answers[self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID] = {
                    self.mf['nombre_guardia_apoyo'] : this_user_name,
                }
            elif key == 'link':
                link_info=access_pass.get('link', '')
                if link_info:
                    #---Se suman los requerimientos de todas las ubicaciones del pase
                    try:
                        requerimientos = self.get_requerimientos_ubicaciones(access_pass.get('ubicacion', []))
                    except Exception as e:
                        print(f"DEBUG REQUERIMIENTOS ERROR: {e}")
                        requerimientos = []
                    try:
                        pass_selected = self.get_detail_access_pass(qr_code=qr_code, get_answers=True)
                    except Exception as e:
                        print(f"DEBUG PASS_SELECTED ERROR: {e}")
                        pass_selected = {'answers': {}}
                    #---Igual que el status: gana lo que venga en este update, si no
                    #   lo que ya estaba guardado, si no la config de la ubicacion.
                    habilitar_context_link = {
                        'habilitar_fotografia': access_pass.get('habilitar_fotografia',
                            pass_selected['answers'].get(self.pase_entrada_fields['habilitar_fotografia'])),
                        'habilitar_identificacion': access_pass.get('habilitar_identificacion',
                            pass_selected['answers'].get(self.pase_entrada_fields['habilitar_identificacion'])),
                    }
                    requerimientos = self.apply_habilitar_overrides(habilitar_context_link, requerimientos)
                    docs = self.get_docs_pase_link(requerimientos, link_info.get('docs', []))
                    link_pass= f"{link_info['link']}?id={link_info['qr_code']}&user={self.user.get('parent_id')}&docs={docs}"
                    answers.update({f"{self.pase_entrada_fields[key]}":link_pass})
            elif key == 'ubicacion':
                # answers[self.pase_entrada_fields['ubicacion_cat']] = {self.mf['ubicacion']:access_pass['ubicacion']}
                ubicaciones = access_pass.get('ubicacion',[])
                if ubicaciones:
                    ubicaciones_list = []
                    for ubi in ubicaciones:
                        ubicaciones_list.append(
                            {
                                self.pase_entrada_fields['ubicacion_cat']:{ self.mf["ubicacion"] : ubi}
                            }
                        )
                    answers.update({self.pase_entrada_fields['ubicaciones']:ubicaciones_list})
            elif key == 'created_from':
                created_from = access_pass.get('created_from')
                if created_from == 'app':
                    created_from = 'pase_de_entrada_app'
                elif created_from == 'web':
                    created_from = 'pase_de_entrada_web'
                elif created_from == 'nueva_visita':
                    created_from = 'nueva_visita'
                elif created_from == 'auto_registro':
                    created_from = 'auto_registro'
                else:
                    created_from = 'nueva_visita'

                if created_from:
                    answers[self.pase_entrada_fields['creado_desde']] = created_from

            elif key == 'visita_a':
                answers[self.mf['grupo_visitados']] = self.access_pass_vista_a(access_pass.get('visita_a',[]))

            elif key == 'perfil_pase':
                # Perfil de Pase
                answers[self.CONFIG_PERFILES_OBJ_ID] = {}
                answers[self.CONFIG_PERFILES_OBJ_ID] = {
                    self.mf['nombre_perfil'] : perfil_pase,
                }
                options = {
                      "group_level": 2,
                      "startkey": [perfil_pase],
                      "endkey": [f"{perfil_pase}\n",{}],
                    }
                cat_perfil = self.catalogo_view(self.CONFIG_PERFILES_ID, self.PASE_ENTRADA, options)
                if len(cat_perfil) > 0:
                    cat_perfil[0][self.mf['motivo']]= [cat_perfil[0].get(self.mf['motivo'])]
                    cat_perfil = cat_perfil[0]
                answers[self.CONFIG_PERFILES_OBJ_ID].update(cat_perfil)
                if answers[self.CONFIG_PERFILES_OBJ_ID].get(self.mf['nombre_permiso']) and \
                   type(answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']]) == str:
                    answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']] = [answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']],]
            elif key == 'archivo_invitacion':
                # id_forma = 121736
                id_forma = self.PASE_ENTRADA
                # id_campo = '673773741b2adb2d05d99d63'
                id_campo = self.pase_entrada_fields['archivo_invitacion']
                tema_cita = access_pass.get("tema_cita")
                descripcion = access_pass.get("descripcion")
                fecha_desde_visita = access_pass.get("fecha_desde_visita")
                fecha_desde_hasta = access_pass.get("fecha_desde_hasta")
                creado_por_email = access_pass.get("link", {}).get("creado_por_email")
                ubicacion = access_pass.get("ubicacion",'')
                nombre = access_pass.get("nombre_pase",'')
                visita_a = access_pass.get("visita_a",'')
                email = access_pass.get("email_pase",'')

                start_datetime = datetime.strptime(fecha_desde_visita, "%Y-%m-%d %H:%M:%S")

                if not fecha_desde_hasta:
                    stop_datetime = start_datetime + timedelta(hours=1)
                else:
                    stop_datetime = datetime.strptime(fecha_desde_hasta, "%Y-%m-%d %H:%M:%S")

                meeting = [
                    {
                        "id": 1,
                        "start": start_datetime,
                        "stop": stop_datetime,
                        "name": tema_cita,
                        "description": descripcion,
                        "location": ubicacion,
                        "allday": False,
                        "rrule": None,
                        "alarm_ids": [{"interval": "minutes", "duration": 10, "name": "Reminder"}],
                        'organizer_name': visita_a,
                        'organizer_email': creado_por_email,
                        "attendee_ids": [{"email": email, "nombre": nombre}, {"email": creado_por_email, "nombre": visita_a}],
                    }
                ]
                respuesta_ics = self.upload_ics(id_forma, id_campo, meetings=meeting)
                file_name = respuesta_ics.get('file_name', '')
                file_url = respuesta_ics.get('file_url', '')

                archivo_invitacion= [
                    {
                        "file_name": f"{file_name}",
                        "file_url": f"{file_url}"
                    }
                ]
                answers.update({f"{self.pase_entrada_fields[key]}": archivo_invitacion})
            else:
                answers.update({f"{self.pase_entrada_fields[key]}":value})

        # --- Acompañantes ---
        #   El front manda los acompañantes en proceso (cada uno con el id de su
        #   pase) y los nuevos que se agreguen; los activos no los manda. Antes se
        #   creaba un pase por cada uno en cada edicion y el grupo se reemplazaba
        #   solo con esos: los pases anteriores quedaban sueltos (duplicados) y los
        #   activos se desligaban del titular. Ahora solo se crean los nuevos y el
        #   grupo conserva los que ya existian.
        acompanantes_por_actualizar = []
        parent_id = qr_code
        if 'acompanantes_grupo' in access_pass:
            registro_actual = self.get_record_by_folio(
                folio, self.PASE_ENTRADA, select_columns={'_id': 1}, limit=1
            ) or {}
            parent_id = registro_actual.get('_id') or qr_code
            grupo, acompanantes_por_actualizar = self._grupo_acompanantes_editado(
                answers, access_pass.get('acompanantes_grupo') or [], parent_id)
            if grupo is not None:
                answers[self.pase_entrada_fields['acompanantes_grupo']] = grupo
                answers[self.pase_entrada_fields['acompanantes']] = len(grupo)

        #---Estatus por vigencia: el front manda el estatus que ya traia el pase,
        #   sin evaluarlo; aqui se corrige si las fechas lo cambian.
        status_vigencia = self._status_pase_editado(parent_id, answers, now_datetime)
        if status_vigencia:
            answers[self.pase_entrada_fields['status_pase']] = status_vigencia

        if answers or folio:
            metadata = self.lkf_api.get_metadata(form_id=self.PASE_ENTRADA)
            metadata.update(self.get_record_by_folio(folio, self.PASE_ENTRADA, select_columns={'_id':1}, limit=1))

            metadata.update({
                    'properties': {
                        "device_properties":{
                            "system": "Addons",
                            "process":"Actualizacion de Pase de Entrada",
                            "accion":'update_full_pass',
                            "folio": folio,
                            "archive": "pase_acceso.py"
                        }
                    },
                    'answers': answers,
                    '_id': qr_code
                })
            res= self.net.patch_forms_answers(metadata)
            #---Los acompañantes en proceso que se editaron desde el titular
            #   tambien se actualizan en su propio pase (igual que update_active_pass).
            if acompanantes_por_actualizar and res.get('status_code') in (200, 201, 202):
                try:
                    requerimientos = self.get_requerimientos_ubicaciones(access_pass.get('ubicacion', []))
                except Exception as e:
                    print(f"Error obteniendo requerimientos para acompañantes: {e}")
                    requerimientos = None
                self._patch_acompanantes_pases(acompanantes_por_actualizar, requerimientos=requerimientos)
            #---Fechas y limites de acceso: los acompañantes los heredan del titular.
            if res.get('status_code') in (200, 201, 202):
                self._heredar_visita_acompanantes(parent_id, answers)
            link_pass = answers.get(self.pase_entrada_fields['link'])
            if link_pass and res.get('status_code') in (200, 201, 202):
                res.setdefault('json', {})['link'] = link_pass
            return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def _status_pase_editado(self, qr_code, answers, now_datetime):
        """
        Estatus de un pase editado desde update_full_pass segun su vigencia.

        - Cancelado no se toca.
        - Vigencia (fecha_desde_hasta) ya pasada: vencido.
        - Estaba vencido y la nueva vigencia sigue en pie: se reevalua con los
          mismos criterios que update_pass (auto activacion, requerimientos,
          autorizacion), asi que puede quedar activo, por_autorizar o proceso.
        - Cualquier otro caso regresa None: se queda el estatus que mando el front.
        """
        if not qr_code:
            return None
        status_field = self.pase_entrada_fields['status_pase']
        hasta_field = self.pase_entrada_fields['fecha_desde_hasta']
        try:
            pass_selected = self.get_detail_access_pass(qr_code=qr_code, get_answers=True) or {}
        except Exception as e:
            print(f"DEBUG STATUS EDITADO ERROR: {e}")
            return None
        answers_previos = pass_selected.get('answers') or {}

        def _status(value):
            return str(self.unlist(value) or '').strip().lower()

        status_previo = _status(answers_previos.get(status_field))
        if 'cancelado' in (status_previo, _status(answers.get(status_field))):
            return None

        vigencia = answers.get(hasta_field) or answers_previos.get(hasta_field)
        if isinstance(vigencia, datetime):
            vigencia = vigencia.strftime('%Y-%m-%d %H:%M:%S')
        vigencia = str(vigencia or '').strip()
        if not vigencia:
            return None
        if len(vigencia) == 10:
            vigencia = f"{vigencia} 23:59:59"

        if vigencia < now_datetime:
            return 'vencido'
        if status_previo != 'vencido':
            return None

        new_answers = deepcopy(answers_previos)
        new_answers.update(answers)
        habilitar_context = {
            'habilitar_fotografia': new_answers.get(self.pase_entrada_fields['habilitar_fotografia']),
            'habilitar_identificacion': new_answers.get(self.pase_entrada_fields['habilitar_identificacion']),
        }
        requerimientos = self.get_requerimientos_pase(new_answers, access_pass=habilitar_context)
        return (self._status_auto_activacion(new_answers, requerimientos=requerimientos)
                or self.access_pass_set_status(new_answers, requerimientos=requerimientos))

    def update_active_pass(self, folio=None, qr_code=None, update_obj={}):
        pass_selected= self.get_detail_access_pass(qr_code=qr_code)
        if not pass_selected.get('fecha_de_caducidad'):
            tipo_visita_pase = 'fecha_fija'
        else:
            tipo_visita_pase = 'rango_de_fechas'

        access_pass = {
            "autorizado_por": pass_selected.get('visita_a', '')[0].get('nombre'),
            "config_dias_acceso": pass_selected.get('limitado_a_dias', []),
            "config_limitar_acceso": pass_selected.get('limite_de_acceso'),
            "descripcion": pass_selected.get('descripcion', ''),
            "email_pase": pass_selected.get('email', ''),
            "enviar_correo": [],
            "enviar_correo_pre_registro": [],
            "fecha_desde_hasta": pass_selected.get('fecha_de_caducidad', ''),
            "fecha_desde_visita": pass_selected.get('fecha_de_expedicion', ''),
            "grupo_areas_acceso": pass_selected.get('grupo_areas_acceso', []),
            "grupo_equipos": update_obj.get('grupo_equipos'),
            "grupo_instrucciones_pase": pass_selected.get('grupo_instrucciones_pase', []),
            "grupo_vehiculos": update_obj.get('grupo_vehiculos'),
            "link": {
                "creado_por_email": update_obj.get('user_email', ''),
                "docs": [],
                "creado_por_id": pass_selected.get('visita_a', '')[0].get('creado_por_id', ''),
                "link": pass_selected.get('link', ''),
                "qr_code": pass_selected.get('_id', '')
            },
            "nombre_pase": pass_selected.get('nombre', ''),
            "perfil_pase": pass_selected.get('tipo_de_pase', ''),
            "qr_pase": pass_selected.get('qr_pase', []),
            "status_pase": pass_selected.get('estatus', ''),
            "telefono_pase": pass_selected.get('telefono', ''),
            "tema_cita": pass_selected.get('tema_cita', ''),
            "tipo_visita": 'alta_de_nuevo_visitante',
            "tipo_visita_pase": tipo_visita_pase,
            "ubicacion": pass_selected.get('ubicacion', ''),
            "visita_a": pass_selected.get('visita_a')[0].get('nombre'),
            "walkin_fotografia": update_obj.get('foto', []),
            "walkin_identificacion": update_obj.get('identificacion', []),
            "archivo_invitacion": [],
        }

        location = access_pass.get('ubicacion', '')

        answers = {}
        perfil_pase = access_pass.get('perfil_pase', 'Visita General')
        user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
        timezone = user_data.get('timezone','America/Monterrey')
        now_datetime =self.today_str(timezone, date_format='datetime')
        answers[self.mf['grupo_visitados']] = []
        answers[self.UBICACIONES_CAT_OBJ_ID] = {}
        answers[self.UBICACIONES_CAT_OBJ_ID][self.f['location']] = location
        answers[self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID] = {}
        answers[self.CONFIG_PERFILES_OBJ_ID] = {}
        answers[self.VISITA_AUTORIZADA_CAT_OBJ_ID] = {}

        cont = 0
        for key, value in access_pass.items():
            cont += 1
            if key == 'grupo_vehiculos':
                vehiculos = access_pass.get('grupo_vehiculos',[])
                if vehiculos:
                    list_vehiculos = []
                    for item in vehiculos:
                        tipo = item.get('tipo_vehiculo','')
                        marca = item.get('marca_vehiculo','')
                        modelo = item.get('modelo_vehiculo','')
                        estado = item.get('nombre_estado','')
                        placas = item.get('placas_vehiculo','')
                        color = item.get('color_vehiculo','')
                        list_vehiculos.append({
                            self.TIPO_DE_VEHICULO_OBJ_ID:{
                                self.mf['tipo_vehiculo']:tipo,
                                self.mf['marca_vehiculo']:marca,
                                self.mf['modelo_vehiculo']:modelo,
                            },
                            self.ESTADO_OBJ_ID:{
                                self.mf['nombre_estado']:estado,
                            },
                            self.mf['placas_vehiculo']:placas,
                            self.mf['color_vehiculo']:color,
                        })
                    answers[self.mf['grupo_vehiculos']] = list_vehiculos
            elif key == 'grupo_equipos':
                equipos = access_pass.get('grupo_equipos',[])
                if equipos:
                    list_equipos = []
                    for item in equipos:
                        tipo = item.get('tipo_equipo','')
                        nombre = item.get('nombre_articulo','')
                        marca = item.get('marca_articulo','')
                        modelo = item.get('modelo_articulo','')
                        color = item.get('color_articulo','')
                        serie = item.get('numero_serie','')
                        list_equipos.append({
                            **self._tipo_equipo_pase(tipo),
                            self.mf['nombre_articulo']:nombre,
                            self.mf['marca_articulo']:marca,
                            self.mf['modelo_articulo']:modelo,
                            self.mf['color_articulo']:color,
                            self.mf['numero_serie']:serie,
                        })
                    answers[self.mf['grupo_equipos']] = list_equipos
            elif key == 'grupo_instrucciones_pase':
                acciones = access_pass.get('grupo_instrucciones_pase',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.pase_entrada_fields['tipo_comentario']:c.get('tipo_de_comentario').lower(),
                                self.pase_entrada_fields['comentario_pase'] :c.get('comentario_pase')
                            }
                        )
                    answers.update({self.pase_entrada_fields['grupo_instrucciones_pase']:acciones_list})
            elif key == 'grupo_areas_acceso':
                acciones = access_pass.get('grupo_areas_acceso',[])
                if acciones:
                    acciones_list = []
                    for c in acciones:
                        acciones_list.append(
                            {
                                self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID : {
                                    self.pase_entrada_fields['nombre_area']:c.get('nombre_area')
                                } ,
                                self.pase_entrada_fields['commentario_area'] :c.get('commentario_area')
                            }
                        )
                    answers.update({self.pase_entrada_fields['grupo_areas_acceso']:acciones_list})
            elif key == 'autorizado_por':
                answers[self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID] = {
                    self.mf['nombre_guardia_apoyo'] : access_pass.get('autorizado_por', ''),
                }
            elif key == 'link':
                link_info=access_pass.get('link', '')
                if link_info:
                    docs=""
                    for index, d in enumerate(link_info["docs"]):
                        if(d == "agregarIdentificacion"):
                            docs+="iden"
                        elif(d == "agregarFoto"):
                            docs+="foto"
                        if index==0 :
                            docs+="-"
                    link_pass= f"{link_info['link']}"
                    answers.update({f"{self.pase_entrada_fields[key]}":link_pass})
            elif key == 'ubicacion':
                answers[self.pase_entrada_fields['ubicacion_cat']] = {self.mf['ubicacion']:access_pass['ubicacion']}
            elif key == 'visita_a':
                answers[self.mf['grupo_visitados']] = []
                visita_a = access_pass.get('visita_a')
                visita_set = {
                    self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID:{
                        self.mf['nombre_empleado'] : visita_a,
                        }
                    }
                options_vistia = {
                      "group_level": 3,
                      "startkey": [location, visita_a],
                      "endkey": [location, f"{visita_a}\n",{}],
                    }
                cat_visita = self.catalogo_view(self.CONF_AREA_EMPLEADOS_CAT_ID, self.PASE_ENTRADA, options_vistia)
                if len(cat_visita) > 0:
                    cat_visita =  {key: [value,] for key, value in cat_visita[0].items() if value}
                visita_set[self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID].update(cat_visita)
                answers[self.mf['grupo_visitados']].append(visita_set)
            elif key == 'perfil_pase':
                answers[self.CONFIG_PERFILES_OBJ_ID] = {}
                answers[self.CONFIG_PERFILES_OBJ_ID] = {
                    self.mf['nombre_perfil'] : perfil_pase,
                }
                options = {
                      "group_level": 2,
                      "startkey": [perfil_pase],
                      "endkey": [f"{perfil_pase}\n",{}],
                    }
                cat_perfil = self.catalogo_view(self.CONFIG_PERFILES_ID, self.PASE_ENTRADA, options)
                if len(cat_perfil) > 0:
                    cat_perfil[0][self.mf['motivo']]= [cat_perfil[0].get(self.mf['motivo'])]
                    cat_perfil = cat_perfil[0]
                answers[self.CONFIG_PERFILES_OBJ_ID].update(cat_perfil)
                if answers[self.CONFIG_PERFILES_OBJ_ID].get(self.mf['nombre_permiso']) and \
                   type(answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']]) == str:
                    answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']] = [answers[self.CONFIG_PERFILES_OBJ_ID][self.mf['nombre_permiso']],]
            elif key == 'archivo_invitacion':
                # id_forma = 121736
                id_forma = self.PASE_ENTRADA
                # id_campo = '673773741b2adb2d05d99d63'
                id_campo = self.pase_entrada_fields['archivo_invitacion']
                tema_cita = access_pass.get("tema_cita")
                descripcion = access_pass.get("descripcion")
                fecha_desde_visita = access_pass.get("fecha_desde_visita")
                fecha_desde_hasta = access_pass.get("fecha_desde_hasta")
                creado_por_email = access_pass.get("link", {}).get("creado_por_email")
                ubicacion = access_pass.get("ubicacion",'')
                nombre = access_pass.get("nombre_pase",'')
                visita_a = access_pass.get("visita_a",'')
                email = access_pass.get("email_pase",'')

                start_datetime = datetime.strptime(fecha_desde_visita, "%Y-%m-%d %H:%M:%S")

                if not fecha_desde_hasta:
                    stop_datetime = start_datetime + timedelta(hours=1)
                else:
                    stop_datetime = datetime.strptime(fecha_desde_hasta, "%Y-%m-%d %H:%M:%S")

                meeting = [
                    {
                        "id": 1,
                        "start": start_datetime,
                        "stop": stop_datetime,
                        "name": tema_cita,
                        "description": descripcion,
                        "location": ubicacion,
                        "allday": False,
                        "rrule": None,
                        "alarm_ids": [{"interval": "minutes", "duration": 10, "name": "Reminder"}],
                        'organizer_name': visita_a,
                        'organizer_email': creado_por_email,
                        "attendee_ids": [{"email": email, "nombre": nombre}, {"email": creado_por_email, "nombre": visita_a}],
                    }
                ]
                respuesta_ics = self.upload_ics(id_forma, id_campo, meetings=meeting)
                file_name = respuesta_ics.get('file_name', '')
                file_url = respuesta_ics.get('file_url', '')

                archivo_invitacion= [
                    {
                        "file_name": f"{file_name}",
                        "file_url": f"{file_url}"
                    }
                ]
                answers.update({f"{self.pase_entrada_fields[key]}": archivo_invitacion})
            else:
                answers.update({f"{self.pase_entrada_fields[key]}":value})

        if answers or folio:
            metadata = self.lkf_api.get_metadata(form_id=self.PASE_ENTRADA)
            metadata.update(self.get_record_by_folio(folio, self.PASE_ENTRADA, select_columns={'_id':1}, limit=1))

            metadata.update({
                    'properties': {
                        "device_properties":{
                            "system": "Addons",
                            "process":"Actualizacion de Pase de Entrada",
                            "accion":'update_full_pass',
                            "folio": folio,
                            "archive": "pase_acceso.py"
                        }
                    },
                    'answers': answers,
                    '_id': qr_code
                })
            res= self.net.patch_forms_answers(metadata)
            return res
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def update_pass_status(self):
        query_update = {}
        user_data = self.lkf_api.get_user_by_id(self.user.get('user_id'))
        timezone = user_data.get('timezone','America/Monterrey')
        today = self.today_str(tz_name=timezone, date_format="datetime")
        query_update = {
            "$and": [{
                "$or":[{
                    f"answers.{self.pase_entrada_fields['fecha_desde_visita']}":{
                        "$lte":today
                        }
                    },
                    {
                        f"answers.{self.pase_entrada_fields['fecha_desde_hasta']}":{
                            "$lte":today
                        },
                    }
                ]
                }]
            }
        records_ = self.search_pass_by_status('activo', query_update)
        records = [ObjectId(req["_id"]) for req in records_]
        update_query= {f"answers.{self.pase_entrada_fields['status_pase']}":"vencido"}
        # return self.cr.update_many({
        #         'form_id':self.PASE_ENTRADA,
        #         'deleted_at':{'$exists':False},
        #         '_id':{
        #             "$in":records
        #         }
        #     }, {"$set": update_query})

        res = self.cr.update_many({
                'form_id':self.PASE_ENTRADA,
                'deleted_at':{'$exists':False},
                '_id':{
                    "$in":records
                }
            }, {"$set": update_query})

        return res.matched_count
        # print("records=",stop)

    def update_paquete(self, data_paquete, folio):
        #---Define Answers
        answers = {}
        for key, value in data_paquete.items():
            if  key == 'ubicacion_perdido':
                answers[self.cons_f['ubicacion_catalog_concesion']] = { self.mf['ubicacion']: value}
            elif  key == 'area_paqueteria':
                 answers[self.cons_f['area_catalog_concesion']] = { self.mf['nombre_area_salida']: value}
            elif  key == 'guardado_en_paqueteria':
                answers[self.LOCKERS_CAT_OBJ_ID] ={self.mf['locker_id']:value}
            elif key == 'proveedor':
                answers[self.PROVEEDORES_CAT_OBJ_ID] = {self.paquetes_fields['proveedor']:value}
            elif key == 'quien_recibe_otro':
                answers[self.cons_f['quien_recibe_otro']] = value
            else:
                answers.update({f"{self.paquetes_fields[key]}":value})
        if answers or folio:
            return self.lkf_api.patch_multi_record( answers = answers, form_id=self.PAQUETERIA, folios=[folio])
        else:
            self.LKFException('No se mandarón parametros para actualizar')

    def visita_a_set_format(self, employee):
        """
        Crea formato de set para pase de acceso
        args:
            employee (json): objeto de self.get_employee_data
        return:
            res (json) : fromato de vista_a pase de acceso
        """
        res = {}
        nombre_visita_a = employee.get('worker_name')
        phone = self.unlist(employee.get('new_user_phone', employee.get('telefono2', employee.get('telefono1',"")))) or ""
        email = self.unlist(employee.get('new_user_email', employee.get('usuario_email', ""))) or ""
        user_id_id = self.unlist(employee.get('user_id_id',employee.get('usuario_id',""))) or ""
        username = self.unlist(employee.get('new_user_username',"")) or ""
        departamento = self.unlist(employee.get('worker_department',"")) or ""
        puesto = self.unlist(employee.get('worker_position',"")) or ""
        #Lo seteamo en una lista porque es campo catlog detail
        res = {self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID: {
                self.mf['nombre_empleado'] : nombre_visita_a,
                self.mf['telefono_visita_a']: [phone, ],
                self.mf['email_visita_a']: [email, ],
                self.mf['id_usuario']: [user_id_id, ],
                self.mf['username']: [username, ],
                self.mf['departamento_empleado']: [departamento, ],
                self.mf['puesto_empleado']: [puesto, ],
                }
            }
        return res

    def validate_access_pass_location(self, qr_code, location):
        #TODO
        last_move = self.get_last_user_move(qr_code, location)
        if self.user_in_facility(last_move.get('status_visita')):
            return True
        return False

    def validate_certificados(self, qr_code, location):
        # Valida los certificados del pase de acceso.
        return True

    def validate_pass_dates(self, access_pass):
        # Valida las fechas del pase de acceso
        return True

    def validate_value_id(self, qr_code):
        try:
            ObjectId(qr_code)
            return True
        except Exception as e:
            return False

    def vehiculo_tipo(self):
        return self.catalogo_vehiculos()

    def vehiculo_marca(self, tipo):
        options = {
            'startkey': [tipo,],
            'endkey': [f"{tipo}\n",{}],
            'group_level':2
        }
        return self.catalogo_vehiculos(options)

    def vehiculo_modelo(self, tipo, marca):
        options = {
            'startkey': [tipo,marca],
            'endkey': [f"{tipo}, {marca}\n",{}],
            'group_level':3
        }
        return self.catalogo_vehiculos(options)

    def visita_a(self, location):
        form_id = self.PASE_ENTRADA
        catalog_id = self.CONF_AREA_EMPLEADOS_CAT_ID
        options = {
            'startkey': [location],
            'endkey': [f"{location}\n",{}],
            'group_level':2
        }
        return self.catalogo_view(catalog_id, form_id, options)

    def visita_a_detail(self, location, visita_a):
        form_id = self.PASE_ENTRADA
        catalog_id = self.CONF_AREA_EMPLEADOS_CAT_ID
        options = {
            'startkey': [location, visita_a],
            'endkey': [location,f"{visita_a}\n",{}],
            'group_level':3
        }
        return self.catalogo_view(catalog_id, form_id, options, detail=True)

    def send_email_and_sms(self, data):
        tipo_notificacion = data.get('tipo', '')
        response = {}

        if tipo_notificacion == 'email':
            response = self.send_email_notification(data, 'Aviso de Acceso', 'Accesos')
        elif tipo_notificacion == 'sms':
            response = self.send_sms_notification(data, 'Accesos')

        if response.get('status_code') >= 400:
            self.LKFException({'title': 'Error al enviar sms', 'msg': f'Response: {response}'})

        return response

    def send_sms_masiv(self, para, texto):
        sms_creds = self.lkf_api.get_sms_creds(use_api_key=True, jwt_settings_key=False)
        masiv_user = sms_creds.get('json', {}).get('masiv_user', '')
        masiv_token = sms_creds.get('json', {}).get('masiv_token', '')
        API_URL = "https://api-sms.masivapp.com/send-message"

        token = base64.b64encode(f"{masiv_user}:{masiv_token}".encode()).decode()

        headers = {
            'Authorization': f'Basic {token}',
            'Content-Type': 'application/json'
        }

        data = {
            'to': para,
            'text': texto,
            "customdata": "CUS_ID_0125",
            "isLongmessage": True,
        }

        try:
            response = requests.post(API_URL, json=data, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                print('Error al enviar SMS', response.status_code, response.text)
                return {
                    'statusCode': response.status_code,
                    'response': response.text
                }

        except Exception as e:
            print('Error al enviar SMS', e)
            return {
                'statusCode': 400,
                'response': str(e)
            }

    def send_email_notification(self, data, asunto_email, enviado_desde=''):
        answers = {}
        metadata = self.lkf_api.get_metadata(form_id=self.ENVIO_DE_NOTIFICACIONES_FORM)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Addons",
                    "Process": "Creación de envio de correo",
                    "Action": "send_email_and_sms",
                }
            },
        })
        answers.update({
            f"{self.envio_correo_fields['tipo_de_notificacion']}": data['tipo'],
            # Sin clase el workflow de Envío de notificaciones no manda el correo.
            f"{self.envio_correo_fields['clase']}": data.get('clase', 'general'),
            f"{self.envio_correo_fields['titulo']}": asunto_email,
            f"{self.envio_correo_fields['nombre']}": data['nombre'],
            f"{self.envio_correo_fields['email_from']}": data['email_from'],
            f"{self.envio_correo_fields['email_to']}": data['email_to'],
            f"{self.envio_correo_fields['msj']}": data['mensaje'],
            f"{self.envio_correo_fields['enviado_desde']}": enviado_desde,
        })
        metadata.update({'answers': answers})
        email_response = self.lkf_api.post_forms_answers(metadata)
        return email_response

    def send_sms_notification(self, data, enviado_desde=''):
        answers = {}
        metadata = self.lkf_api.get_metadata(form_id=self.ENVIO_DE_NOTIFICACIONES_FORM)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Addons",
                    "Process": "Creación de envio de sms",
                    "Action": "send_email_and_sms",
                }
            },
        })
        answers.update({
            f"{self.envio_correo_fields['tipo_de_notificacion']}": data['tipo'],
            f"{self.envio_correo_fields['titulo']}": 'Aviso de Acceso',
            f"{self.envio_correo_fields['nombre']}": data['nombre'],
            f"{self.envio_correo_fields['phone_to']}": data['phone_to'],
            f"{self.envio_correo_fields['msj']}": data['mensaje'],
            f"{self.envio_correo_fields['enviado_desde']}": enviado_desde,
        })
        metadata.update({'answers': answers})
        sms_response = self.lkf_api.post_forms_answers(metadata)
        return sms_response

    def create_proveedor_de_paqueteria(self, proveedor):
        metadata = self.lkf_api.get_metadata(form_id=self.PROVEEDORES_FORM)
        metadata.update({
            'properties': {
                'device_properties': {
                    'System': 'Script',
                    'Module': 'Accesos',
                    'Process': 'OCR Paqueteria',
                    'Action': 'create_proveedor_de_paqueteria',
                    'File': 'lkf_addons/addons/accesos/app.py',
                }
            },
            'answers': {
                self.f['nombre_comercial']: proveedor,
                self.f['razon_social']: proveedor,
                self.f['tipo_de_proveedor']: 'paqueteria',
            }
        })
        res = self.lkf_api.post_forms_answers(metadata)
        if res.get('status_code') not in [200, 201, 202]:
            self.LKFException({"title": "Error en crear proveedor de paqueteria", "msg": "No se pudo crear correctamente el registro."})
        return res

    def create_class_google_wallet(self, data, qr_code):
        ISSUER_ID = '3388000000022924601'
        CLASS_ID = f'{ISSUER_ID}.ProdPassClass'

        google_wallet_creds = self.lkf_api.get_user_google_wallet(use_api_key=True, jwt_settings_key=False)
        QR_CODE_VALUE = qr_code
        OBJECT_ID = f'{ISSUER_ID}.pase-entrada-{QR_CODE_VALUE}-{uuid.uuid4()}'

        credentials_data = google_wallet_creds.get('data', {})
        private_key = credentials_data.get('private_key')
        client_email = credentials_data.get('client_email')

        credentials = service_account.Credentials.from_service_account_info(
            credentials_data,
            scopes=['https://www.googleapis.com/auth/wallet_object.issuer']
        )

        auth_req = Request()
        credentials.refresh(auth_req)
        access_token = credentials.token

        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json',
        }

        class_url = f'https://walletobjects.googleapis.com/walletobjects/v1/genericClass/{CLASS_ID}'
        class_check = requests.get(class_url, headers={'Authorization': f'Bearer {access_token}'})

        if class_check.status_code != 200:
            class_body = {
                "id": CLASS_ID,
            }
            response = requests.post(
                'https://walletobjects.googleapis.com/walletobjects/v1/genericClass',
                headers=headers,
                json=class_body
            )
            print("Status code:", response.status_code)
            print("Response text:", response.text)

        response = self.create_pass_google_wallet(OBJECT_ID, CLASS_ID, QR_CODE_VALUE, data, headers, client_email, private_key)
        return response

    def create_pass_google_wallet(self, object_id, class_id, qr_code, data, headers, client_email, private_key):
        nombre = data.get('nombre', '')
        ubicaciones_list = data.get('ubicacion', '')
        format_ubicacion = self.format_ubicaciones_to_google_pass(ubicaciones_list)
        address = data.get('address', '')
        visita_a = data.get('visita_a', '')
        empresa = data.get('all_data', {}).get('empresa', '')
        num_accesos = data.get('all_data', {}).get('config_limitar_acceso', 1)
        if str(num_accesos) in ('0', '0.0'):
            num_accesos = 'Ilimitados'
        fecha_desde = data.get('all_data', {}).get('fecha_desde_visita', '')
        fecha_hasta = data.get('all_data', {}).get('fecha_hasta_visita', '')
        if not fecha_hasta:
            fecha_hasta = fecha_desde

        object_body = {
            "id": object_id,
            "classId": class_id,
            "state": "ACTIVE",
            "genericType": "GENERIC_TYPE_UNSPECIFIED",
            "cardTitle": {
                "defaultValue": {
                    "language": "es-MX",
                    "value": empresa
                }
            },
            "subheader": {
                "defaultValue": {
                    "language": "es-MX",
                    "value": 'Pase de Entrada'
                }
            },
            "header": {
                "defaultValue": {
                    "language": "es-MX",
                    "value": f'Visita a: {visita_a}'
                }
            },
            "logo": {
                "sourceUri": {
                    "uri": "https://f001.backblazeb2.com/file/app-linkaform/public-client-126/71202/60b81349bde5588acca320e1/698ac1135d6fad2b3d15bf84.png"
                }
            },
            "hexBackgroundColor": "#FFFFFF",
            "groupingInfo": {
                "sortIndex": 1,
                "groupingId": "pase_de_entrada",
            },
            "textModulesData": [
                {
                    "id": "ubicacion",
                    "header": "UBICACION",
                    "body": format_ubicacion
                },
                {
                    "id": "fecha_entrada",
                    "header": "FECHA DESDE",
                    "body": fecha_desde
                },
                {
                    "id": "fecha_salida",
                    "header": "FECHA HASTA",
                    "body": fecha_hasta
                },
                {
                    "id": "accesos",
                    "header": "ACCESOS",
                    "body": num_accesos
                },
                {
                    "id": "vehiculos",
                    "header": "",
                    "body": ""
                },
                {
                    "id": "equipos",
                    "header": "",
                    "body": ""
                }
            ],
            "barcode": {
                "type": "QR_CODE",
                "value": qr_code,
                "alternateText": "Muestra tu QR para ingresar"
            },
        }

        requests.post(
            'https://walletobjects.googleapis.com/walletobjects/v1/genericObject',
            headers=headers,
            json=object_body
        )

        jwt_payload = {
            "iss": client_email,
            "aud": "google",
            "origins": [],
            "typ": "savetowallet",
            "payload": {
                "genericObjects": [
                    {"id": object_id}
                ]
            }
        }

        signed_jwt = jwt.encode(jwt_payload, private_key, algorithm='RS256')
        save_url = f'https://pay.google.com/gp/v/save/{signed_jwt}'
        print('Agrega tu pase con este link:', save_url)

        return save_url

    def format_ubicaciones_to_google_pass(self, ubicaciones_list):
        if not ubicaciones_list:
            return ''
        if len(ubicaciones_list) == 1:
            return self.unlist(ubicaciones_list)
        if len(ubicaciones_list) == 2:
            return f"{ubicaciones_list[0]} y {ubicaciones_list[1]}"
        return ', '.join(ubicaciones_list[:-1]) + ' y ' + ubicaciones_list[-1]

    def force_quit_all_persons(self, location: str):
        #---Sin ubicacion el $match abarcaria las visitas abiertas de toda la cuenta
        if not location or not str(location).strip():
            self.LKFException({
                'title': 'Ubicación requerida',
                'msg': 'Indica la ubicación para registrar la salida masiva.',
                'status_code': 400,
            })
        match = {
            "deleted_at": {"$exists": False},
            "form_id": self.BITACORA_ACCESOS,
            f"answers.{self.mf['tipo_registro']}": "entrada",
        }

        if location:
            match[f"answers.{self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.mf['ubicacion']}"] = location

        query = [
            {'$match': match},
            {'$project': {
                '_id': 1,
                'folio': 1,
            }},
        ]
        data = self.format_cr(self.cr.aggregate(query))
        format_data = {"data": data,
            "status_code": 200,
            "json": {
                "msg": "No hay personas dentro por registrar salida."
            }
        }
        if data:
            # [1477] Se cierra por _id, no por folio: el _id siempre viene en el
            #   aggregate y el folio no esta garantizado (sin folio la visita se
            #   quedaba abierta sin avisar). El folio solo se usa para los mensajes.
            record_ids = [str(record['_id']) for record in data if record.get('_id')]
            etiquetas = {str(record['_id']): record.get('folio') or str(record['_id']) for record in data if record.get('_id')}
            # [1477] Hora del empleado, igual que la entrada y que do_out.
            fecha_hora_str = self.today_str(self._zona_empleado(), date_format='datetime')
            replace_answers = {
                self.mf['fecha_salida']: fecha_hora_str,
                self.mf['tipo_registro']: 'salida',
                # [1477] En un cierre general no se sabe a que hora salio cada
                #   persona: la duracion se marca como tal en vez de inventarla.
                self.mf['duracion']: 'Cierre general',
            }
            #---Un patch por registro, igual que do_out. Con el lote completo el servidor
            #   responde 202 en segundo plano y no aplica la salida.
            def patch_registro(record_id):
                return self.lkf_api.patch_multi_record(answers=deepcopy(replace_answers), form_id=self.BITACORA_ACCESOS, record_id=[record_id])

            with ThreadPoolExecutor(max_workers=10) as executor:
                responses = dict(zip(record_ids, executor.map(patch_registro, record_ids)))

            #---El status del patch no basta: se confirma en la BD qué visitas siguen abiertas
            # [1477] La confirmacion tambien es por _id.
            match['_id'] = {'$in': [ObjectId(r) for r in record_ids]}
            pendientes = [str(record.get('_id')) for record in self.cr.find(match, {'_id': 1})]
            if pendientes:
                print('========== Log:', simplejson.dumps({etiquetas.get(p, p): responses.get(p) for p in pendientes}, indent=2, default=str))
                self.LKFException({
                    'title': 'Error',
                    'msg': f'No se pudo registrar la salida de {len(pendientes)} de {len(record_ids)} visitas en {location}: {", ".join(etiquetas.get(p, p) for p in pendientes)}.',
                    'status_code': 500,
                })
            format_data = {
                # Se sigue regresando la lista de folios, como antes, para no romper al front.
                "data": [etiquetas[r] for r in record_ids],
                "status_code": 200,
                "json": {
                    "msg": f'Salida masiva en {location} ejecutada correctamente.',
                    "total": len(record_ids),
                }
            }
        return format_data

    def upload_pdf_as_image(self, id_forma_seleccionada, id_field, pdf_url, convert_all=False):
        # 1. Descargar PDF desde la URL
        try:
            response = requests.get(pdf_url)
            response.raise_for_status()
        except Exception as e:
            print("Error al descargar el PDF:", e)
            return {"error": "Fallo al descargar el PDF"}

        # 2. Convertir PDF a imágenes
        try:
            images = convert_from_bytes(response.content, dpi=150)
        except Exception as e:
            print("Error al convertir el PDF:", e)
            return {"error": "Fallo al convertir el PDF"}

        temp_dir = tempfile.gettempdir()

        if convert_all and len(images) > 1:
            # 3a. Guardar todas las imágenes en un archivo ZIP
            zip_path = os.path.join(temp_dir, "converted_images.zip")
            with ZipFile(zip_path, 'w') as zipf:
                for i, img in enumerate(images):
                    img_path = os.path.join(temp_dir, f"page_{i+1}.png")
                    img.save(img_path, "PNG")
                    zipf.write(img_path, arcname=f"page_{i+1}.png")
                    os.remove(img_path)
            file_to_upload_path = zip_path
            filename = "converted_images.zip"
        else:
            # 3b. Guardar solo la primera imagen como PNG
            img_path = os.path.join(temp_dir, "converted_image.png")
            images[0].save(img_path, "PNG")
            file_to_upload_path = img_path
            filename = "converted_image.png"

        rb_file = open(file_to_upload_path, 'rb')
        dir_file = {'File': rb_file}

        try:
            upload_data = {'form_id': id_forma_seleccionada, 'field_id': id_field}
            upload_url = self.lkf_api.post_upload_file(data=upload_data, up_file=dir_file)
            rb_file.close()
        except Exception as e:
            rb_file.close()
            os.remove(file_to_upload_path)
            print("Error al subir el archivo:", e)
            return {"error": "Fallo al subir el archivo"}

        try:
            file_url = upload_url['data']['file']
            update_file = {'file_name': filename, 'file_url': file_url}
        except KeyError:
            print('No se pudo obtener la URL del archivo')
            update_file = {"error": "Fallo al obtener la URL del archivo"}
        finally:
            os.remove(file_to_upload_path)

        return update_file

###### Funciones de rondines #####

    def clean_text(self, texto):
        """
        Limpia texto: minúsculas, espacios y puntos por guiones bajos, elimina acentos
        """
        if not isinstance(texto, str):
            return ""

        texto = texto.lower()                # Minúsculas
        texto = texto.replace(" ", "_")      # Espacios → guiones bajos
        texto = texto.replace(".", "_")      # Puntos → guiones bajos

        # Eliminar acentos
        texto = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')

        return texto

    def complete_rondines(self, records):
        status = {}
        answers = {}
        bad_items = []
        good_items = []

        if not records:
            return {'status_code': 400, 'type': 'error', 'msg': 'No records provided', 'data': {}}

        db_name = f'clave_{self.user_id}'
        # self.cr_db = self.get_couch_user_db(db_name)
        for item in records:
            _id = item.get('_id', None)
            _rev = item.get('_rev', None)

            if not _id or not _rev:
                bad_items.append(item)
                continue

            record = self.get_couch_record(_id=_id, _rev=_rev)

            if record.get('status_code') in [400, 404, 461, 462]:
                bad_items.append(item)
                continue

            if record.get('status_user') == 'completed':
                good_items.append(_id)
                record['inbox'] = False
                record['status'] = 'received'
                record['updated_at'] = self.today_str( date_format='datetime')
                self.cr_db.save(record)

        answers[self.f['estatus_del_recorrido']] = 'realizado'
        if good_items:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=good_items)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                status = {'status_code': 200, 'type': 'success', 'msg': 'Rondines completed successfully', 'data': {}}
            else:
                status = {'status_code': 400, 'type': 'error', 'msg': res, 'data': {}}
        if bad_items:
            status.update({'data': {'bad_items': bad_items, 'good_items': good_items}})
        return status

    def get_app_menus(self, user_id):
        """Menus moviles del usuario segun su ultimo registro de CONFIGURACION_MENUS.
        La cuenta padre no tiene registro de menus y tiene acceso a todo: le tocan todos."""
        if str(user_id) == str(self.account_id):
            return set(self.catalogos_offline_por_menu)
        records = self._menu_config_records(user_ids=[user_id])
        if not records:
            return set()
        return self._mobile_menus(records[0].get('elementos'))

    def offline_catalog_ids(self, menus):
        """Catalogos que la app necesita offline para esos menus moviles, sin repetir."""
        ids = []
        for menu in sorted(menus):
            for catalog_id in self.catalogos_offline_por_menu.get(menu, []):
                if self._valid_item_id(catalog_id) and catalog_id not in ids:
                    ids.append(catalog_id)
        return ids

    def get_user_catalogs(self, catalog_ids=None):

        dbs = {}
        # Varios nombres de self.f apuntan al mismo field_id; al invertirlo gana el ultimo
        # que se cargo, y si cambia el orden de carga la app recibe otro nombre y deja de
        # encontrar el campo. Estos quedan fijos con el nombre que la app ya lee.
        labels_fijos = {
            '663e5d44f5b8a7ce8211ed0f': 'note_booth',
            '663e5c57f5b8a7ce8211ed0b': 'ubicacion',
            '6654187fc85ce22aaf8bb070': 'new_city',
            '638a9a99616398d2e392a9f5': 'id_usuario',
            '62c5ff407febce07043024dd': 'note_guard',
            '663bc4ed8a6b120eab4d7f1e': 'worker_department',
            '663bc4c79b8046ce89e97cf4': 'worker_position',
            '663bd36eb19b7fb7d9e97ccb': 'note_guard_close',
            '663fb45992f2c5afcfe97ca8': 'nombre_area_salida',
        }
        try:
            fields_invertido = {v: k for k, v in self.f.items()}
            fields_invertido.update(labels_fijos)
            for catalog_id in (self.clave10_catalogs if catalog_ids is None else catalog_ids):
                item = {}
                version = "00.00"
                print('catalog_id', catalog_id)
                info_catalog = self.lkf_api.get_catalog_id_fields(catalog_id)
                catalog_name = self.clean_text(info_catalog.get('catalog', {}).get('name', ''))
                catalog_fields = info_catalog.get('catalog', {}).get('fields', [])
                catalog_updated_at = info_catalog.get('catalog', {}).get('updated_at', '')

                field_items = {}
                for field in catalog_fields:
                    if not field.get('field_type') in ['catalog']:
                        field_items.update({
                            field.get('field_id'): fields_invertido.get(field.get('field_id'), self.clean_text(field.get('label', '')))
                        })

                if catalog_updated_at:
                    date_part = catalog_updated_at[:10]
                    dt = datetime.strptime(date_part, '%Y-%m-%d')
                    version = f"{dt.year % 100:02d}.{dt.month:02d}"

                item = {
                    'db_name': f'catalog_records_{info_catalog.get("catalog", {}).get("catalog_id", 0)}',
                    'field_name': field_items,
                    'version': version,
                    'host': '',
                    'filter': ''
                }
                dbs[catalog_name] = item
        except Exception as e:
            return {'status_code': 400, 'msg': 'error', 'data': str(e)}
        return {'status_code': 200, 'msg': 'success', 'data': dbs}

    def get_folio_incidencia(self, record_id):
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_INCIDENCIAS,
                "_id": ObjectId(record_id)
            }},
            {"$limit": 1},
            {"$sort": {"created_at": -1}},
            {"$project": {
                "_id": 0,
                "folio": "$folio"
            }}
        ]
        response = self.format_cr(self.cr.aggregate(query))
        format_response = self.unlist(response)
        return format_response

    def get_couch_record(self, _id=None, _rev=None):
        if not _id:
            return {'status_code': 400, 'type': 'error', 'msg': 'ID is required', 'data': {}}

        max_retries = 3
        wait_time = 2

        for attempt in range(max_retries):
            # self.cr_db = self.get_couch_user_db(db_name)
            record = self.cr_db.get(_id, revs_info=True)
            if not record:
                return {'status_code': 404, 'type': 'error', 'msg': 'Record not found', 'data': {}}

            current_rev = record.rev
            all_revs = [r['rev'] for r in record['_revs_info'] if r['status'] == 'available']

            if _rev == current_rev:
                attachments = record.get("_attachments", {})
                print('===> Revisión actual encontrada')
                return record
            elif _rev in all_revs:
                print(f'===> Revisión vieja, ultima revision registrada: {current_rev}')
                return {'status_code': 461, 'type': 'error', 'msg': 'Old revision found', 'data': {}}
            else:
                print(f'===> Revisión aún no propagada (Intento {attempt + 1}/{max_retries})')
                if attempt < max_retries - 1:
                    time_module.sleep(wait_time)
                else:
                    return {'status_code': 462, 'type': 'error', 'msg': 'Revision not yet propagated', 'data': {}}

    def heic_to_jpg(self, image_data, attachment_name):
        """
        LKF rechaza .heic (UPLOAD_FILE_INVALID_FORMAT), que es como llegan las fotos de la
        galeria del iPhone. Las convierte a JPG; si no se puede, regresa el archivo tal cual.
        """
        if self.get_extension(attachment_name) not in ('.heic', '.heif'):
            return image_data, attachment_name
        try:
            import io
            import pillow_heif
            from PIL import Image
            pillow_heif.register_heif_opener()
            img = Image.open(io.BytesIO(image_data))
            buffer = io.BytesIO()
            img.convert('RGB').save(buffer, format='JPEG', quality=85)
            return buffer.getvalue(), f"{os.path.splitext(attachment_name)[0]}.jpg"
        except Exception as e:
            print('No se pudo convertir HEIC a JPG:', attachment_name, e)
            return image_data, attachment_name

    def upload_file_from_couchdb(self, image_data, attachment_name, id_forma_seleccionada, id_field):
        image_data, attachment_name = self.heic_to_jpg(image_data, attachment_name)
        temp_dir = tempfile.gettempdir()
        temp_file_path = os.path.join(temp_dir, attachment_name)

        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(image_data)

        rb_file = open(temp_file_path, 'rb')
        dir_file = {'File': rb_file}

        try:
            upload_data = {'form_id': id_forma_seleccionada, 'field_id': id_field}
            upload_url = self.lkf_api.post_upload_file(data=upload_data, up_file=dir_file)
            rb_file.close()
        except Exception as e:
            rb_file.close()
            os.remove(temp_file_path)
            print("Error al subir el archivo:", e)
            return {"error": "Fallo al subir el archivo"}

        try:
            file_url = upload_url['data']['file']
            update_file = {'file_name': attachment_name, 'file_url': file_url}
        except (KeyError, TypeError):
            # Si LKF rechaza el archivo (ej. UPLOAD_FILE_INVALID_FORMAT con .heic), 'data'
            # llega como texto y no como dict.
            print('No se pudo obtener la URL del archivo', upload_url)
            update_file = {"error": f"Fallo al obtener la URL del archivo: {upload_url.get('json') or upload_url.get('data')}"}
        finally:
            os.remove(temp_file_path)
        return update_file

    def build_area_inspection_map(self, data):
        """
        Construye:
        {
            'areas': {'nombre area': form_id},
            'inspection_ids': {
                form_id: [schema_preguntas]
            }
        }
        """
        result = {
            'areas': {},
            'inspection_ids': {}
        }
        for item in data:
            area_name = item.get(self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID,{}).get(self.f['nombre_area'])
            for _, value in item.items():
                if not value or not isinstance(value, dict):
                    continue
                # Sin nombre de forma (area sin inspeccion) el catalogo puede traer un form_id
                # por defecto residual; no debe generar preguntas.
                nombre_forma_key = self.mf.get('nombre_forma')
                if nombre_forma_key and self.f['form_id'] in value and not self.unlist(value.get(nombre_forma_key)):
                    continue
                form_id = self.unlist(value.get(self.f['form_id'] ))
                if form_id:
                    result['areas'][area_name] = form_id
                if form_id not in result['inspection_ids']:
                    result['inspection_ids'][form_id] = self.get_form_question_schema(form_id)
        return result

    def get_form_question_schema(self, form_id):
        """
        Obtiene las pregutnas del formulario. Solo regiresa las pregutnas aceptadas por el rondin
        Args:
            form_id: el id de la forma a buscar y regresar con esuquema de pregutnas
        Regresa el esquema de preguntas de una forma de Linkaform:
        [
            {
                'pregunta': '...',
                'tipo': 'radio|checkbox|decimal|integer|text',
                'opciones': [...],
                'required': True|False
            }
        ]
        """
        res = self.lkf_api.get_form_id_fields(form_id)
        if not res:
            return []

        form_info = res[0] if isinstance(res, list) else res
        fields = form_info.get('fields', [])

        questions = []
        for field in fields:
            field_type = field.get('field_type')
            if field_type not in self.INSPECTION_ACCEPTED_TYPES:
                continue

            question_schema = {}
            options = field.get('options', [])
            if field_type == 'integer':
                field_properties = field.get('properties', {})
                field_min = field_properties.get('min')
                field_max = field_properties.get('max')
                if field_min or field_max:
                    field_type = 'slider'
                    question_schema['min'] = field_min or 0
                    question_schema['max'] = field_max or field_min + 100

            question_schema.update({
                'pregunta': field.get('label', ''),
                'field_id': field.get('field_id', ''),
                'tipo': field_type,
                'opciones': [opt.get('label') for opt in options if opt.get('label')],
                'required': field.get('required', False),
            })
            questions.append(question_schema)

        return questions

    def assign_user_inbox(self, data):
        """
        Asigna registro a usuario
        """
        user_id_to_assign = self.unlist(data.get(self.USUARIOS_OBJ_ID, {}).get(self.mf['id_usuario'], ''))
        print('user_id_to_assign',user_id_to_assign)
        if not user_id_to_assign:
            self.LKFException('No se encontro id de usuario en el registro a asignar')
        db_name = f'clave_{user_id_to_assign}'
        #sete la base de datos del usuario
        self.cr_db = self.get_couch_user_db(db_name)
        record = self.cr_db.get(str(self.record_id))
        #test borrar esto
        # if record:
        if False:
            return {'status_code': 202, 'type': 'success', 'msg': 'Ya existe el registro', 'data': {}}

        user_name_to_assign = data.get(self.USUARIOS_OBJ_ID, {}).get(self.mf['nombre_usuario'], '')
        nombre_recorrido = data.get(self.CONFIGURACION_RECORRIDOS_OBJ_ID, {}).get(self.mf['nombre_del_recorrido'], '')
        ubicacion_recorrido = data.get(self.CONFIGURACION_RECORRIDOS_OBJ_ID, {}).get(self.Location.f['location'], '')

        recorrido_info = self.get_info_recorrido(nombre_recorrido, ubicacion_recorrido)
        print('recorrido_info',recorrido_info)
        print('data',data)

        #! Revisar timezone en bitacora si sera necesario
        # user_data = self.lkf_api.get_user_by_id(self.user_id)
        # user_timezone = user_data.get('timezone', 'America/Mexico_City')

        status = {}
        lat = 0.0
        long = 0.0
        if len(self.geolocation) > 1:
            lat = self.geolocation[0]
            long = self.geolocation[1]
        epoc_today = int(time_module.time())
        #obtiene las areas bien formateadas
        format_check_areas = self.get_area_images(data.get(self.f['areas_del_rondin'], []))
        inpections_by_area = self.build_area_inspection_map(data.get(self.f['areas_del_rondin'], []))

        for i in format_check_areas:
            form_id = inpections_by_area['areas'].get(i['area'])
            i['inspeccion'] = inpections_by_area['inspection_ids'].get(form_id, {})
            i['inspeccion_form_id'] = form_id
            i['checked'] = False
            i['checked_at'] = ''
            i['check_area_id'] = ''

        inbox_record = {
            "_id": self.record_id,
            "type": "rondin",
            "inbox": True,
            "status": "synced",
            "folio": getattr(self, 'folio', None),
            "status_user": "new",
            "created_at": epoc_today,
            "updated_at": self.today_str( date_format='datetime'),
            "created_by_id": user_id_to_assign,
            "created_by_name": user_name_to_assign,
            "geolocation": {
                "lat": lat,
                "long": long
            },
            "record": {
                "user_name": user_name_to_assign,
                "nombre_rondin": nombre_recorrido,
                "ubicacion_rondin": ubicacion_recorrido,
                "tipo_rondin": data.get(self.f['tipo_rondin'], 'qr'),
                "duracion_estimada": recorrido_info.get('duracion_estimada', ''),
                "fecha_programada": data.get(self.f['fecha_programacion'], ''),
                "fecha_inicio": "",
                "fecha_finalizacion": "",
                "fecha_pausa": "",
                "fecha_reanudacion": "",
                "ultimo_check_area_id": "",
                "check_areas": format_check_areas,
            }
        }
        try:
            result = self.cr_db.save(inbox_record)
            if result:
                status = {'status_code': 200, 'type': 'success', 'msg': 'Inbox assigned successfully', 'data': {
                    'assigned_user_id': user_id_to_assign,
                    'assigned_user': user_name_to_assign,
                    'bitacora_record_id': self.record_id,
                    'bitacora_ubicacion': ubicacion_recorrido,
                    'bitacora_nombre_rondin': nombre_recorrido,
                    'bitacora_fecha_programada': data.get(self.f['fecha_programacion'], ''),
                }}
        except Exception as e:
            status = {'status_code': 400, 'type': 'error', 'msg': str(e), 'data': {}}
        return status

    def get_info_recorrido(self, nombre_recorrido, ubicacion_recorrido):
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.CONFIGURACION_DE_RECORRIDOS_FORM,
                f"answers.{self.f['nombre_del_recorrido']}": nombre_recorrido,
                f"answers.{self.Location.UBICACIONES_CAT_OBJ_ID}.{self.Location.f['location']}": ubicacion_recorrido
            }},
            {"$limit": 1},
            {"$project": {
                "_id": 0,
                "duracion_estimada": f"$answers.{self.f['duracion_estimada']}",
            }}
        ]
        res = self.cr.aggregate(query)
        format_res = {}
        if res:
            res = list(res)
            if res:
                format_res = self.unlist(res)
        return format_res

    #### Check de area >>>

    def sync_check_area_to_lkf(self, complete_record):
        """
        Sincroniza un registro de couchdb a linkaform
        """
        status = {}
        rondin_id = complete_record.get('rondin_id', '')
        record_id = complete_record.get('_id', None)
        record = complete_record.get('record', {})
        attachments_result = self.do_attachments(complete_record)
        complete_record = attachments_result['updated_record']
        if isinstance(record, dict) and 'status_code' in record:
            #Para que es esto, preguntar a Paco????
            print('neta aqui?????')
            return record
        # else:
        #     payload.update({
        #         'record_id': record_id,
        #         'rondin_id': rondin_id
        #     })
        inspeccion = record.get('inspeccion', {})
        inspeccion_form_id = record.get('inspeccion_form_id', '')
        if inspeccion_form_id and inspeccion:
            inspeccion_previa = record.get('inspeccion_record_id', '')
            metadata = self.update_inspeccion(inspeccion_previa, complete_record, inspeccion_form_id) if inspeccion_previa else None
            if metadata is not None:
                response_inspeccion = {'json': {'id': inspeccion_previa}}
            else:
                response_inspeccion, metadata = self.create_inspeccion(complete_record, inspeccion_form_id)
            inspeccion_id = response_inspeccion.get('json', {}).get('id', '')
            complete_record['record']['inspeccion_record_id'] = inspeccion_id
            #TODO: EN CASO DE ERROR QUE SUCEDE?
            if not inspeccion_id:
                raise self.LKFException({
                    'msg': f"No se pudo crear la inspeccion: {response_inspeccion.get('json', response_inspeccion)}",
                    'status_code': response_inspeccion.get('status_code', 400),
                })
            self.insert_images_and_comments_into_inspeccion(metadata, inspeccion_form_id, inspeccion_id)
        response = self.create_check_area(complete_record)
        if response.get('status_code') in [200, 201, 202, 208,]:
            complete_record['status'] = 'received'
            #TODO delete backward compatibility
            complete_record['folio'] = response.get('json', {}).get('folio', '')
            status = {'status_code': 200, 'type': 'success', 'msg': 'Record received successfully', 'data': {}}
        else:
            if response.get('status_code') == 400:
                last_error = response.get('json',{})
            else:
                last_error = response.get('json',{}).get('error', 'sync_check_area_to_lkf: Error creating record.')

            status = {'status_code': response.get('status_code'), 'type': 'success', 'msg': last_error, 'data': {}}

            if response.get('status_code') == 400 and response.get('json',{}).get('code',0) == 8:
                # El check ya existe en Mongo: se actualiza con la ultima version de CouchDB
                update_res = self.update_check_area(complete_record)
                if update_res.get('status_code') == 202:
                    complete_record['status'] = 'received'
                    complete_record.pop('last_error', None)
                    status = {'status_code': 208, 'type': 'success', 'msg': 'El check ya existia, se actualizo con su ultima version', 'data': {}}
                else:
                    complete_record['status'] = 'error'
                    complete_record['last_error'] = last_error
                    status = {'status_code': 400, 'type': 'error', 'msg': f'El check ya existia pero no se pudo actualizar: {update_res}', 'data': {}}
            else:
                status = {'status_code': response.get('status_code',400), 'type': 'error', 'msg': last_error, 'data': {}}
                complete_record['status'] = 'error'
                complete_record['last_error'] = last_error
        res = self.cr_db.save(complete_record)
        return status

    def find_check_area_in_rondines(self, check_area_id):
        rondines = self.cr_db.find({
            "selector": {
                "type": "rondin",
                "record.check_areas": {
                    }
                },
            "limit": 1
            },
        )

        rondin = next(iter(rondines), None)
        if not rondin:
            return None

        check_areas = rondin.get('record', {}).get('check_areas', [])
        for item in check_areas:
            if item.get('check_area_id') == check_area_id:
                return {
                    'rondin_id': rondin.get('_id'),
                    'rondin': rondin,
                    'check_area': item
                }

        return None

    def process_single_check_for_rondin(self, rec):
        """
        Procesa un check_area y regresa info util para agruparla por rondin_id.
        """
        _id = rec.get('_id')
        rondin_id = rec.get('rondin_id') or rec.get('record', {}).get('rondin_id', '')
        area_name = rec.get('record', {}).get('area') or rec.get('record', {}).get('incidente_area', '?')
        print(f"  [check] _id={_id} area={area_name} rondin_id={rondin_id}")

        res = self.sync_check_area_to_lkf(complete_record=rec)
        print(f"  [check] resultado sync → status_code={res.get('status_code')} msg={res.get('msg','')}")
        check_info = {
            "check_id": _id,
            "status_code": res.get('status_code'),
            "ok": res.get('status_code') in [200, 201, 202, 208],
            "record": rec.get('record', {}),
            "folio": rec.get('folio', ''),
            "type": rec.get('type'),
        }

        if not rondin_id:
            print(f"  [check] rondin_id no encontrado en rec, buscando en rondines...")
            check_data = self.find_check_area_in_rondines(_id)
            rondin_id = check_data.get('rondin_id') if check_data else None
            print(f"  [check] rondin_id encontrado: {rondin_id}")
        return {
            "rondin_id": rondin_id,
            "check": check_info,
            "raw_result": res
        }

    def process_check_area_stage(self, check_records, threading=True):
        """
        Procesa todos los checks en paralelo.
        Cuando terminan, los agrupa por rondin_id.
        """
        checks_by_rondin = {}
        if not check_records:
            return checks_by_rondin

        # Tetsting purposes...
        if not threading:
            self.process_single_check_for_rondin(check_records[0])
        else:
            with ThreadPoolExecutor(max_workers=20) as executor:
                futures = {
                    executor.submit(self.process_single_check_for_rondin, rec): rec
                    for rec in check_records
                }

                for future in as_completed(futures):
                    rec = futures[future]

                    try:
                        result = future.result()
                        rondin_id = result.get('rondin_id') or 'unknown'

                        checks_by_rondin.setdefault(rondin_id, []).append(result['check'])

                        with self.results_lock:
                            self.results["result"].append(result["raw_result"])
                            if result["check"]["ok"]:
                                self.results["success"] += 1
                            else:
                                self.results["failed"] += 1
                                self.results["errors"].append({
                                    "id": rec.get('_id'),
                                    "error": result["raw_result"].get("msg")
                                })

                    except Exception as e:
                        import traceback
                        print(f"  [check ERROR] _id={rec.get('_id')} error={e}")
                        print(traceback.format_exc())
                        with self.results_lock:
                            self.results["failed"] += 1
                            self.results["errors"].append({
                                "id": rec.get('_id'),
                                "error": str(e)
                            })

        return checks_by_rondin

    #### Check de area <<<

    ### Rondines >>>

    def fix_rondines(self):
        fecha_inicio = datetime(2026, 4, 24, 0, 0, 0)
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_RONDINES,
                "version": {
                    "$gte": 3,
                },
                "created_at": {
                    "$gte": fecha_inicio,
                }
            }},
            {"$project": {
                "_id": 1,
                "folio": 1,
                "answers": 1,
                "other_versions":1 #temporal para debug, borrar
            }}
        ]
        response = self.cr.aggregate(query)
        for r in response:
            print('record', r['_id'])
            self.fix_rondin(r)

    def fix_rondin(self, record):
        merge_areas = {}
        record_id = record['_id']
        def extract_objectid(uri):
            return uri.strip('/').split('/')[-1]

        def merge_area_into(merge_areas, area):
            """Merge un dict de área al acumulador, sin sobreescribir con vacíos."""
            key = area.get('incidente_area', '').strip()
            if not key:
                return
            if key not in merge_areas:
                merge_areas[key] = {}
            for field, value in area.items():
                if value not in (None, '', [], {}):
                    merge_areas[key][field] = value

        def process_version_record(ver_record, version_label):
            areas = ver_record.get('areas_del_rondin', [])
            if not areas:
                print(f"  [{version_label}] Sin áreas → skip")
                return
            print(f"  [{version_label}] {len(areas)} áreas encontradas")
            for area in areas:
                merge_area_into(merge_areas, area)

        for v in record.get('other_versions',[]):
            ver_id = extract_objectid(v['uri'])
            ver_record = self.get_version_rec(ver_id)
            if not ver_record:
                print(f"  [v{v['version']}] No encontrado en answer_version")
                continue
            process_version_record(ver_record, f"v{v['version']} id={ver_id}")

            # 2. Incluir el registro actual (form_answers) — puede tener info que no está en ninguna versión
        process_version_record(record, "actual (form_answers)")
        areas_list = []
        for area in merge_areas.values():
            areas_list.append({
                self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID: {
                    self.f['nombre_area']: area.get('incidente_area', '').strip(),
                },
                self.f['fecha_hora_inspeccion_area']: area.get('fecha_hora_inspeccion_area', ''),
                self.f['foto_evidencia_area_rondin']: area.get('foto_evidencia_area_rondin', []),
                self.f['comentario_area_rondin']: area.get('comentario_area_rondin', ''),
                self.f['url_registro_rondin']: area.get('url_registro_rondin', ''),
                self.f['url_inspeccion_area_rondin']: area.get('url_inspeccion_area_rondin', ''),
                self.f['duracion_traslado_area']: area.get('duracion_traslado_area', ''),
            })


        update_query = {"_id": ObjectId(record_id)}
        update_payload = {
            "$set": {
                f"answers.{self.f['areas_del_rondin']}": all_areas_sorted
            }
        }


        import json
        print("\n=== DRY RUN payload (primeras 2 áreas) ===")
        preview = {
            "$set": {
                f"answers.{self.f['areas_del_rondin']}": all_areas_sorted[:2]
            }
        }
        # print(json.dumps(preview, indent=2, default=str))

        # Descomentar cuando estés listo:
        result = self.cr.update_one(update_query, update_payload)
        print(f"\nUpdate result: matched={result.matched_count}, modified={result.modified_count}")
        return result

    def get_version_rec(self, record_id):
        self.cr_versions = self.net.get_collections(collection='answer_version')
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.BITACORA_RONDINES,
                "_id": ObjectId(record_id)
            }},
            {"$project": {
                "_id": 1,
                "folio": 1,
                "answers": 1,
                "other_versions":1
            }}
        ]
        response = self.format_cr(self.cr_versions.aggregate(query))
        format_response = self.unlist(response)
        return format_response

    def get_rondin_checks(self, rondin_id):
        """
        Busca en mongodb todos los checks de area que pertenezcan a un rondin.
        Args:
            rondin_id (ObjectId|str): ObjectId del rondin a buscar
        Return:
            checks (list): Lista de json con la info del check
        """
        # Match por el id del rondin al final de la url, sin importar protocolo ni host:
        # los checks ya creados pueden traer http:// y el entorno actual armar https://
        # (o al reves), y con comparacion exacta esos checks quedaban fuera del rondin.
        rondin_url_re = f"/#/records/detail/{re.escape(str(rondin_id))}$"
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.CHECK_UBICACIONES,
                f"answers.{self.f['bitacora_rondin_url']}": {"$regex": rondin_url_re}
            }},
            {"$sort": {"created_at": 1}},
            {"$project": {
                "_id": 1,
                "folio": 1,
                "answers": 1,
                "created_at": 1,
            }}
        ]
        response = self.format_cr(self.cr.aggregate(query))
        # El nombre del área queda etiquetado como 'note_booth' (no 'incidente_area') en el
        # labeling de CHECK_UBICACIONES -- sin este fallback, todos los checks colapsaban a la
        # misma llave '' y solo sobrevivía el último en el dict resultante.
        return {self.unlist(x.get('incidente_area') or x.get('note_booth', '')): x for x in response}

    def get_incidencias_from_checks(self, checks_for_rondin):
        """
        Extrae y normaliza las incidencias de una lista de checks de área.
        Args:
            checks_for_rondin (list): Lista de checks retornada por get_rondin_checks()
        Returns:
            incidencias (list): Lista de dicts normalizados con info de cada incidencia
        """
        incidencias = []

        for area_name, check in checks_for_rondin.items():
            # Hora local del check capturada en la app; created_at es la hora (UTC) en que se
            # proceso el sync y no la de la incidencia.
            fecha_check = check.get('fecha_hora_inspeccion_area') or check.get('fecha_inspeccion_area') or check.get('created_at', '')
            grupo_incidencias = check.get('grupo_incidencias_check', [])

            if not grupo_incidencias:
                continue

            for incidencia in grupo_incidencias:
                # El catalogo de incidencias viene dentro de LISTA_INCIDENCIAS_CAT_OBJ_ID

                incidencia.update({
                    'area':               area_name,
                    'fecha_incidencia':   fecha_check,
                    })
            incidencias += grupo_incidencias
        return incidencias

    def get_inspeccion_by_url(self, url):
        """
        Busca en mongodb el registro de inspeccion al que apunta la url del check.
        Args:
            url (str): url_inspeccion del check (.../records/detail/<id>)
        Returns:
            inspeccion (dict): form_id, answers, comments, images y media del registro, o {}
        """
        match = re.search(r'([0-9a-f]{24})$', url or '')
        if not match:
            return {}
        record = self.cr.find_one(
            {'_id': ObjectId(match.group(1)), 'deleted_at': {'$exists': False}},
            {'form_id': 1, 'answers': 1, 'comments': 1, 'images': 1, 'media': 1}
        )
        return record or {}

    def _comentario_inspeccion(self, inspeccion, field_id):
        """
        Regresa el comentario de una pregunta, ya sea texto plano o la lista nativa de
        comments de Linkaform ([{data, created_by, created_at, ...}]).
        """
        comentario = (inspeccion.get('comments') or {}).get(field_id, '')
        if isinstance(comentario, list):
            return '\n'.join(c.get('data', '') for c in comentario if isinstance(c, dict) and c.get('data'))
        return comentario or ''

    def _fotos_inspeccion(self, inspeccion, field_id):
        """
        Regresa las fotos de una pregunta (images de hoy o media nativo) con el formato de
        un campo de imagenes de Linkaform.
        """
        fotos = []
        for key in ('images', 'media'):
            entradas = (inspeccion.get(key) or {}).get(field_id, []) or []
            if isinstance(entradas, dict):
                entradas = [entradas]
            for entrada in entradas:
                if not isinstance(entrada, dict):
                    continue
                # media nativo: cada entrada es {created_by..., data: [ {file_name, file_url} ]}
                archivos = entrada['data'] if isinstance(entrada.get('data'), list) else [entrada]
                for foto in archivos:
                    if isinstance(foto, dict) and foto.get('file_url'):
                        fotos.append({'file_name': foto.get('file_name', ''), 'file_url': foto['file_url']})
        return fotos

    def get_hallazgos_from_checks(self, checks_for_rondin):
        """
        Arma los hallazgos (respuestas "no") de las inspecciones ligadas a los checks de
        area, con el texto de la pregunta en lugar del field_id.
        Args:
            checks_for_rondin (dict): Checks retornados por get_rondin_checks()
        Returns:
            hallazgos (list): Filas del grupo hallazgos_inspeccion de la bitacora
        """
        hallazgos = []
        preguntas_por_forma = {}
        for area_name, check in checks_for_rondin.items():
            url = self.unlist(check.get('url_inspeccion', ''))
            inspeccion = self.get_inspeccion_by_url(url)
            if not inspeccion:
                continue

            form_id = inspeccion.get('form_id')
            if form_id not in preguntas_por_forma:
                preguntas_por_forma[form_id] = {
                    p.get('field_id'): p.get('pregunta', '') for p in self.get_form_question_schema(form_id)
                }

            for field_id, valor in (inspeccion.get('answers') or {}).items():
                if not isinstance(valor, str) or valor.lower() != 'no':
                    continue
                hallazgos.append({
                    self.f['hallazgo_area']: area_name,
                    self.f['hallazgo_pregunta']: preguntas_por_forma[form_id].get(field_id, field_id),
                    self.f['hallazgo_respuesta']: 'No',
                    self.f['hallazgo_comentario']: self._comentario_inspeccion(inspeccion, field_id),
                    self.f['hallazgo_fotos']: self._fotos_inspeccion(inspeccion, field_id),
                    self.f['hallazgo_url_inspeccion']: url,
                })
        return hallazgos

    def get_incidencias_from_rondin_record(self, rondin_record):
        """
        Extrae y normaliza las incidencias reportadas a nivel rondín (record.incidencia_rondin
        en CouchDB), a diferencia de las incidencias reportadas dentro de un check de área.
        Args:
            rondin_record (json): El documento de CouchDB del rondin (type='rondin')
        Returns:
            incidencias (list): Lista de dicts normalizados con info de cada incidencia,
                mismo formato que get_incidencias_from_checks()
        """
        incidencias = []
        incidencias_rondin = (rondin_record or {}).get('record', {}).get('incidencia_rondin', [])
        for incidencia in incidencias_rondin:
            incidencias.append({
                'area':                          '',
                'fecha_incidencia':              incidencia.get('fecha', ''),
                'categoria':                      incidencia.get('categoria', ''),
                'sub_categoria':                  incidencia.get('sub_categoria', ''),
                'incidencia':                     incidencia.get('incidente') or incidencia.get('otro_incidente', ''),
                'comentario_incidente_bitacora':  incidencia.get('comentario', ''),
                'incidente_accion':               incidencia.get('accion', ''),
                'incidente_evidencia':            incidencia.get('evidencia', []),
                # audios/videos/etc. (no imagen) viajan en 'audios'; en LinkaForm van en Documento
                'incidente_documento':            (incidencia.get('documento') or []) + (incidencia.get('audios') or []),
            })
        return incidencias

    def create_bitacora_rondin(self, rondin_id, rondin_record):
        """
        Crea el registro de BITACORA_RONDINES en Linkaform para un rondín que se originó
        en el cliente (rondín libre o iniciado desde el catálogo de recorridos -- ver
        mapConfigToRondinDoc.ts en clave10-app, doc con inbox=False) y por lo tanto nunca
        tuvo una bitácora previa con la que hacer match por connection_record_id en
        get_bitacora_by_id. A diferencia de los rondines programados (assign_user_inbox
        ya los deja creados en Linkaform con inbox=True antes de que el móvil los toque).

        Se fuerza el mismo rondin_id como _id del nuevo registro en Linkaform (mismo
        patrón que config_area, línea 12523: metadata.update({'id': _id})), así queda
        con connection_record_id == rondin_id desde la primera versión y las siguientes
        sincronizaciones lo encuentran con el get_bitacora_by_id(rondin_id) de siempre.
        Args:
            rondin_id (str): _id del doc de CouchDB (rondin_record), forzado también
                como _id del nuevo registro en Linkaform.
            rondin_record (json): El documento de CouchDB del rondin.
        Return:
            bitacora_in_lkf (json|None): El registro recién creado (mismo formato que
                get_bitacora_by_id), o None si falló la creación.
        """
        record = rondin_record.get('record', {})
        try:
            metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_RONDINES)
            metadata.update({
                'id': str(self.get_valid_object_id(rondin_id)),
                "properties": {
                    "device_properties": {
                        "System": "Script",
                        "Module": "Accesos",
                        "Process": "Creación de bitácora para rondín iniciado desde la app",
                        "Action": "create_bitacora_rondin",
                        "File": "accesos/app.py"
                    }
                }
            })
            answers = {
                self.f['fecha_programacion']: self._ensure_date_str(record.get('fecha_programada', '')),
                self.f['fecha_inicio_rondin']: self._ensure_date_str(record.get('fecha_inicio', '')),
                self.f['estatus_del_recorrido']: 'en_proceso',
                self.f['areas_del_rondin']: [],
                self.USUARIOS_OBJ_ID: {
                    self.f['new_user_complete_name']: rondin_record.get('created_by_name', ''),
                    self.f['new_user_id']: [rondin_record.get('created_by_id')],
                    self.f['new_user_email']: [self.user.get('email', '')]
                },
                self.CONFIGURACION_RECORRIDOS_OBJ_ID: {
                    self.f['nombre_del_recorrido']: record.get('nombre_rondin', ''),
                    self.f['ubicacion_recorrido']: record.get('ubicacion_rondin', '')
                }
            }
            metadata.update({'answers': answers})
            res = self.lkf_api.post_forms_answers(metadata)
        except Exception as e:
            print(f"  [create_bitacora_rondin] EXCEPTION creando bitácora para rondin_id={rondin_id}: {e}")
            # Otro sync concurrente (la app dispara uno por cada check/pausa/reanudación, y
            # al reconectar se van varios juntos) pudo haberla creado con el mismo _id.
            return self.get_bitacora_by_id(rondin_id) or None

        if res.get('status_code') not in (200, 201, 202):
            print(f"  [create_bitacora_rondin] ERROR creando bitácora para rondin_id={rondin_id}: {res}")
            return self.get_bitacora_by_id(rondin_id) or None

        print(f"  [create_bitacora_rondin] bitácora creada para rondin_id={rondin_id}")
        return self.get_bitacora_by_id(rondin_id)

    def sync_rondin_to_lkf(self, rondin_id, rondin_record=None):
        """
        Sincroniza la bitácora del rondín hacia Linkaform ya sea usando checks ya procesados. O
        Actualizar o cerrar el rondin en linkaform.
        Args:
            rondin_id (ObjectId): Id del registro
            rondin_record (json): El registro de couchdb
        Return
            status (json): json el la respueta del servidor
        """
        print(f"\n  [sync_rondin] rondin_id={rondin_id}")
        status = {}
        if not rondin_record:
            # Este sync se disparó solo por un check de área suelto (Stage 3), sin el
            # documento 'rondin' en el mismo batch. Se lee el estado real en CouchDB antes
            # de buscar la bitácora: un rondín libre en proceso necesita su inbox=False
            # para que se le cree la bitácora, y para saber si ya se finalizó (o canceló).
            rondin_record = self.cr_db.get(rondin_id) or {}
        bitacora_in_lkf = self.get_bitacora_by_id(rondin_id)
        if not bitacora_in_lkf and rondin_record.get('inbox') is False:
            # Rondín iniciado desde la app (libre o desde catálogo): nunca existió una
            # bitácora previa en Linkaform, hay que crearla en vez de reportar 404.
            bitacora_in_lkf = self.create_bitacora_rondin(rondin_id, rondin_record)
        if not bitacora_in_lkf:
            print(f"  [sync_rondin] ERROR: bitácora no encontrada en LKF para rondin_id={rondin_id}")
            # Sin _id (rondin_id 'unknown' o doc borrado del dispositivo) el save crearía
            # un doc nuevo sin type en CouchDB.
            if rondin_record.get('_id'):
                rondin_record['status'] = 'not_found'
                rondin_record['last_error'] = 'Rondin record not found on users database.'
                self.cr_db.save(rondin_record)
            return {
                'status_code': 404,
                'type': 'error',
                'msg': f'No se encontró bitácora en LKF para rondin_id={rondin_id}',
                'data': {}
            }
        print(f"  [sync_rondin] bitácora encontrada folio={bitacora_in_lkf.get('folio')}")

        incidencia_for_rondin = []
        # Obtiene los checks que se han contestado del rondin de Mongodb
        checks_for_rondin = self.get_rondin_checks(rondin_id)

        # Enriquecer checks con checked_at del doc CouchDB (que tiene la hora local real por área)
        couch_dates = {
            ca.get('area'): ca.get('checked_at')
            for ca in (rondin_record or {}).get('record', {}).get('check_areas', [])
            if ca.get('checked_at')
        }
        for area_name, check in checks_for_rondin.items():
            if couch_dates.get(area_name) and not (check.get('fecha_hora_inspeccion_area') or check.get('fecha_inspeccion_area')):
                check['fecha_hora_inspeccion_area'] = couch_dates[area_name]
                print(f"    [enrich] {area_name!r} → checked_at={couch_dates[area_name]!r}")

        print(f"  [sync_rondin] checks_for_rondin ({len(checks_for_rondin)}): {list(checks_for_rondin.keys())}")
        for area, chk in checks_for_rondin.items():
            fecha = chk.get('fecha_hora_inspeccion_area') or chk.get('fecha_inspeccion_area') or chk.get('created_at', '')
            print(f"    área={area!r}  fecha_inspeccion={chk.get('fecha_hora_inspeccion_area')!r}  created_at={chk.get('created_at')!r}  → usará={fecha!r}")
        incidencia_for_rondin = self.get_incidencias_from_checks(checks_for_rondin)
        if rondin_record.get('record', {}).get('incidencia_rondin'):
            self.do_attachments(rondin_record)
            incidencia_for_rondin += self.get_incidencias_from_rondin_record(rondin_record)
        data = rondin_record or {
            '_id': rondin_id,
            'record': {},
            'status_user': ''
        }
        bitacora_response = self.update_bitacora_with_retry(
            bitacora_in_lkf,
            data,
            incidencia_for_rondin,
            checks_for_rondin
        )
        print('bitacora_response',bitacora_response)
        # solo si existe documento rondin y se sincronizó bien, marcar received
        if rondin_record and bitacora_response.get('status_code') in [200, 201, 202]:
            try:
                # El status ('received' o 'synced' si faltan check_area) ya lo fijo y guardo
                # update_bitacora; aqui solo se baja el inbox en memoria.
                rondin_record['inbox'] = False
            except Exception as e:
                return {
                    'status_code': 409,
                    'type': 'error',
                    'msg': f'Bitácora actualizada pero no se pudo marcar rondín como received: {e}',
                    'data': {'bitacora_response': bitacora_response}
                }

        if bitacora_response.get('status_code') in [200, 201, 202]:
            status = {'status_code': 200, 'type': 'success', 'msg': 'Rondín actualizado correctamente', 'data': {}}
        else:
            status = {'status_code': 400, 'type': 'error', 'msg': bitacora_response, 'data': {}}
            self.mark_couch_sync_error(rondin_record, bitacora_response)

        return status

    def parse_lkf_missing_fields(self, response):
        """
        Convierte el error de validacion de LinkaForm ({field_id: {msg, label}}) en una
        lista legible: [{'field_id', 'label', 'msg'}]. Es lo que le falta al registro.
        """
        missing = []
        body = (response or {}).get('json') if isinstance(response, dict) else None
        if not isinstance(body, dict):
            return missing
        for field_id, info in body.items():
            if isinstance(info, dict) and (info.get('msg') or info.get('label')):
                msg = info.get('msg')
                missing.append({
                    'field_id': field_id,
                    'label': info.get('label', ''),
                    'msg': ', '.join(msg) if isinstance(msg, list) else (msg or ''),
                })
        return missing

    def mark_couch_sync_error(self, record, response):
        """
        Marca el documento de CouchDB como error (status='error') y guarda en
        last_error / missing_fields que falto, para que la app lo pueda mostrar.
        """
        if not isinstance(record, dict) or not record.get('_id'):
            return
        try:
            missing = self.parse_lkf_missing_fields(response)
            if missing:
                last_error = '; '.join(f"{m['label'] or m['field_id']}: {m['msg']}" for m in missing)
            else:
                last_error = (response or {}).get('json') or (response or {}).get('msg') or 'Error al sincronizar el rondin'
                if isinstance(last_error, dict):
                    last_error = last_error.get('error') or last_error.get('exception') or str(last_error)
            record['status'] = 'error'
            record['last_error'] = last_error
            record['missing_fields'] = missing
            record['error_status_code'] = (response or {}).get('status_code')
            self.cr_db.save(record)
        except Exception as e:
            print(f"  [mark_couch_sync_error] no se pudo guardar el error en couch: {e}")

    def process_rondin_stage(self, rondin_records):
        rondin_results = []

        if not rondin_records:
            return rondin_results

        if hasattr(self, 'test') and self.test:
            rondin_results = []
            for rec in rondin_records:
                rondin_id = rec.get('_id')
                rondin_results.append(self.sync_rondin_to_lkf(rondin_id, rec))
        else:

            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {}

                for rec in rondin_records:
                    rondin_id = rec.get('_id')
                    futures[executor.submit(
                        self.sync_rondin_to_lkf,
                        rondin_id,
                        rec
                    )] = rec

                for future in as_completed(futures):
                    rec = futures[future]
                    try:
                        result = future.result()
                        rondin_results.append(result)

                        with self.results_lock:
                            self.results["result"].append(result)
                            if result.get("status_code") in [200, 201, 202, 208]:
                                self.results["success"] += 1
                            else:
                                self.results["failed"] += 1
                                self.results["errors"].append({
                                    "id": rec.get('_id'),
                                    "error": result.get("msg")
                                })

                    except Exception as e:
                        with self.results_lock:
                            self.results["failed"] += 1
                            self.results["errors"].append({
                                "id": rec.get('_id'),
                                "error": str(e)
                            })

        return rondin_results

    def update_rondines_from_checks(self, checks_by_rondin):
        """
        Actualiza el Rondin, segun los check que se estan sincronizando. Este caso aplica para cuando un rondin esta pausado o en progreso
        Pero ya cuenta con checks de ubicacion, el rondin se va auto rellenando.
        """
        results = []

        if not checks_by_rondin:
            return results

        #TEST puposes
        # for rondin_id, checks in checks_by_rondin.items():
        #     self.sync_rondin_to_lkf(rondin_id, checks, None)
        # print(stop)
        if hasattr(self, 'test') and self.test:
            for rondin_id in checks_by_rondin:
                results.append(self.sync_rondin_to_lkf(rondin_id))
        else:

            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {
                    executor.submit(self.sync_rondin_to_lkf, rondin_id): rondin_id
                    for rondin_id in checks_by_rondin
                }

                for future in as_completed(futures):
                    rondin_id = futures[future]
                    try:
                        result = future.result()
                        results.append({
                            'rondin_id': rondin_id,
                            'result': result
                        })

                        with self.results_lock:
                            self.results["result"].append(result)
                            if result.get("status_code") in [200, 201, 202, 208]:
                                self.results["success"] += 1
                            else:
                                self.results["failed"] += 1
                                self.results["errors"].append({
                                    "id": rondin_id,
                                    "error": result.get("msg")
                                })

                    except Exception as e:
                        with self.results_lock:
                            self.results["failed"] += 1
                            self.results["errors"].append({
                                "id": rondin_id,
                                "error": str(e)
                            })

        return results

    ### Rondines <<<

    def get_bitacora_by_id(self, record_id):
        # record_id es el _id de la primera versión (lo que couch guarda como rondin_id),
        # pero LinkaForm crea un _id nuevo en cada patch (versionado) sin marcar el anterior
        # como deleted_at. connection_record_id se mantiene estable entre todas las versiones,
        # así que hay que buscar por ahí y tomar la más reciente, o si no se pierden los cambios
        # de la última sincronización (dedup de incidencias, areas, etc. quedan obsoletos).
        try:
            query = [
                {"$match": {
                    "deleted_at": {"$exists": False},
                    "form_id": self.BITACORA_RONDINES,
                    "connection_record_id": self.get_valid_object_id(record_id)
                }},
                {"$sort": {"updated_at": -1}},
                {"$limit": 1},
                {"$project": {
                    "_id": 1,
                    "folio": 1,
                    "answers": 1,
                    "other_versions:":1 #temporal para debug, borrar
                }}
            ]
            response = self.format_cr(self.cr.aggregate(query))
            format_response = self.unlist(response)
        except:
            format_response = []

        return format_response

    def _format_fecha(self, fecha):
        fecha_str = ""
        if fecha:
            try:
                s = fecha.replace("Z", "+00:00")
                dt = datetime.fromisoformat(s)
                fecha_str = dt.strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                fecha_str = ""
        return fecha_str

    def format_ids_incidencias_to_bitacora(self, data):
        # data puede venir "fresca" (de get_incidencias_from_checks/get_incidencias_from_rondin_record,
        # con llaves 'area'/'fecha_incidencia') o ya "existente" (de bitacora_in_lkf tras _labels(),
        # con llaves 'nombre_area_salida'/'fecha_hora_incidente_bitacora') — se soportan ambas.
        area = data.get('area')
        if area is None:
            area = data.get('nombre_area_salida', '')
        fecha_str = self._format_fecha(data.get('fecha_incidencia') or data.get('fecha_hora_incidente_bitacora'))
        res = {
                self.Location.AREAS_DE_LAS_UBICACIONES_SALIDA_OBJ_ID: {
                    self.f['nombre_area_salida']: area,
                },
                self.f['fecha_hora_incidente_bitacora']: fecha_str,
                self.LISTA_INCIDENCIAS_CAT_OBJ_ID: {
                    self.f['categoria']: data.get('categoria', ''),
                    self.f['sub_categoria']: data.get('sub_categoria', ''),
                    self.f['incidencia']: data.get('incidencia', ''),
                },
                self.f['url_incidencia_bitacora']: data.get('url_incidencia_bitacora', ''),
                self.f['incidente_open']: data.get('incidente_open', ''),
                self.f['comentario_incidente_bitacora']: data.get('comentario_incidente_bitacora', ''),
                self.f['incidente_accion']: data.get('incidente_accion', ''),
                self.f['incidente_evidencia']: [i for i in data.get('incidente_evidencia', []) if i.get('file_url', '')],
                self.f['incidente_documento']: [i for i in data.get('incidente_documento', []) if i.get('file_url', '')],
            }
        return res

    def get_incidencias_nuevas_rondin(self, bitacora_in_lkf, new_incidencias):
        """
        Filtra las incidencias que aun no existen en la bitacora de rondines
        Args:
            bitacora_in_lkf (json): El rondin con el cual se esta trabajando
            new_incidencias (json): Json de las incidencias entradas en los checks
        Return:
            nuevas (list): Incidencias (formato original) que no existian previamente en la bitacora
        """
        incidencias_existentes = bitacora_in_lkf.get('bitacora_rondin_incidencias', [])
        existentes = {self._incidencia_key(i) for i in incidencias_existentes}
        nuevas = []
        for incidencia in new_incidencias:
            if self._incidencia_key(incidencia) not in existentes:
                nuevas.append(incidencia)
        return nuevas

    def _incidencia_key(self, incidencia):
        """
        Llave de identidad de una incidencia, valida para la 'fresca' (de los checks o del
        rondin: llaves 'area'/'fecha_incidencia') y para la ya guardada en la bitacora
        ('nombre_area_salida'/'fecha_hora_incidente_bitacora'). No incluye la fecha: la hora
        de una incidencia puede corregirse entre syncs (antes se tomaba la hora de proceso
        en UTC) y con ella en la llave el re-sync de un rondin duplicaba sus incidencias.
        """
        area = incidencia.get('area')
        if area is None:
            area = incidencia.get('nombre_area_salida', '')
        return tuple(
            self.unlist(v) or ''
            for v in (
                incidencia.get('incidencia'),
                incidencia.get('categoria'),
                area,
                incidencia.get('comentario_incidente_bitacora'),
                incidencia.get('incidente_accion'),
            )
        )

    def format_incidencias_to_bitacora(self, bitacora_in_lkf, new_incidencias):
        """
        Formate las incidencias para injectarlas al registro de bitacora de rondines
        Si el registro de Bitacora de rondines tiene incidencias existente las toma encuenta
        Args:
            bitacora_in_lkf (json): El rondin con el cual se esta trabajando
            new_incidencias (json): Json de las incidencias entradas en los checks
        Return:
            incidencias_list (list): Lista con json en el formto de ids para dar de alta en el rondin
        """
        incidencias_existentes = bitacora_in_lkf.get('bitacora_rondin_incidencias', [])
        nuevas = self.get_incidencias_nuevas_rondin(bitacora_in_lkf, new_incidencias)
        # Las existentes se colapsan por llave (se limpian duplicados de syncs previos) y
        # toman la hora vigente de la incidencia fresca equivalente, si la hay.
        frescas = {}
        for incidencia in new_incidencias:
            frescas.setdefault(self._incidencia_key(incidencia), incidencia)
        existentes_unicas = {}
        for incidencia in incidencias_existentes:
            key = self._incidencia_key(incidencia)
            if key in existentes_unicas:
                continue
            fresca = frescas.get(key)
            if fresca:
                incidencia = dict(incidencia)
                if fresca.get('fecha_incidencia'):
                    incidencia['fecha_incidencia'] = fresca['fecha_incidencia']
                # Archivos que el check ya trae con url y la bitacora aun no tiene (p. ej.
                # audios que antes no se subian): se completan en el re-sync.
                for campo in ('incidente_evidencia', 'incidente_documento'):
                    archivos = [i for i in (fresca.get(campo) or []) if i.get('file_url')]
                    if archivos:
                        incidencia[campo] = archivos
            existentes_unicas[key] = incidencia
        incidencias_list = [self.format_ids_incidencias_to_bitacora(i) for i in nuevas]
        incidencias_list += [self.format_ids_incidencias_to_bitacora(i) for i in existentes_unicas.values()]
        return incidencias_list

    def get_crear_incidencias_automatico(self, nombre_recorrido, ubicacion_recorrido):
        """
        Lee del recorrido (Configuracion de Recorridos) si debe crear en automatico el
        registro en Bitacora de Incidencias cuando el rondin o un check de area reporta
        una incidencia. Por default esta apagado: sin configuracion, sin el campo o sin
        recorrido regresa False.
        Args:
            nombre_recorrido (str): Nombre del recorrido
            ubicacion_recorrido (str): Ubicacion del recorrido
        Return:
            bool: True solo si el campo esta en 'si'
        """
        if not nombre_recorrido:
            return False
        match = {
            "deleted_at": {"$exists": False},
            "form_id": self.CONFIGURACION_DE_RECORRIDOS_FORM,
            f"answers.{self.f['nombre_del_recorrido']}": nombre_recorrido,
        }
        if ubicacion_recorrido:
            match[f"answers.{self.Location.UBICACIONES_CAT_OBJ_ID}.{self.Location.f['location']}"] = ubicacion_recorrido
        recorrido = self.cr.find_one(match, {'answers': 1}, sort=[('updated_at', -1)])
        valor = ((recorrido or {}).get('answers') or {}).get(self.f['crear_incidencias_automatico'], '')
        return self.clean_text(self.unlist(valor)) == 'si'

    def create_incidencia_bitacora_from_rondin(self, incidencia, ubicacion='', rondin_id='', origen='Rondín'):
        """
        Crea el registro de la incidencia en self.BITACORA_INCIDENCIAS a partir de una
        incidencia detectada en un check de area del rondin.
        Args:
            incidencia (json): Incidencia en formato original (area, fecha_incidencia, categoria, sub_categoria, incidencia, ...)
            ubicacion (str): Ubicacion del rondin. Va en el mismo catalogo que el area
                (AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID); sin ella el registro no sale en el
                listado de incidencias, que filtra por ubicacion.
            rondin_id (str): Id del registro del rondin; se guarda como url del registro padre
                (traceback).
            origen (str): Texto del campo Origen: "Rondín: <recorrido> | <folio>" (ver origen_rondin_label).
        Return:
            res (json): Respuesta de post_forms_answers
        """
        metadata = self.lkf_api.get_metadata(form_id=self.BITACORA_INCIDENCIAS)
        metadata.update({
            "properties": {
                "device_properties": {
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de incidencia desde rondín",
                    "Action": "create_incidencia_bitacora_from_rondin",
                    "File": "accesos/app.py"
                }
            }
        })
        answers = {
            self.incidence_fields['incidencia_catalog']: {
                self.incidence_fields['categoria']: incidencia.get('categoria', ''),
                self.incidence_fields['sub_categoria']: incidencia.get('sub_categoria', ''),
                self.incidence_fields['incidencia']: incidencia.get('incidencia', ''),
            },
            self.incidence_fields['area_incidencia_catalog']: {
                self.incidence_fields['ubicacion_incidencia']: ubicacion or '',
                self.incidence_fields['area_incidencia']: incidencia.get('area', ''),
            },
            self.incidence_fields['estatus']: 'abierto',
            self.incidence_fields['origen_incidencia']: origen or 'Rondín',
            self.incidence_fields['prioridad_incidencia']: incidencia.get('prioridad_incidencia', 'leve'),
            self.incidence_fields['notificacion_incidencia']: incidencia.get('notificacion_incidencia', 'no'),
            self.incidence_fields['fecha_hora_incidencia']: incidencia.get('fecha_incidencia', ''),
            self.incidence_fields['comentario_incidencia']: incidencia.get('comentario_incidente_bitacora', ''),
            self.incidence_fields['evidencia_incidencia']: [i for i in incidencia.get('incidente_evidencia', []) if i.get('file_url', '')],
            self.incidence_fields['documento_incidencia']: [i for i in incidencia.get('incidente_documento', []) if i.get('file_url', '')],
        }
        if rondin_id:
            answers[self.incidence_fields['url_registro_padre']] = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{rondin_id}"
        metadata.update({'answers': answers})
        return self.lkf_api.post_forms_answers(metadata)

    def origen_rondin_label(self, nombre_recorrido='', folio=''):
        """
        Texto del campo Origen de una incidencia generada en un rondin:
        "Rondín: <nombre del recorrido> | <folio del rondin>". El front reconoce el
        prefijo "Rondín" para abrir el panel del rondin con url_registro_padre.
        """
        partes = [p for p in (nombre_recorrido, folio) if p]
        return f"Rondín: {' | '.join(partes)}" if partes else 'Rondín'

    def get_ubicacion_rondin(self, record_couch, bitacora_in_lkf):
        """
        Ubicacion del rondin. Varios alias comparten el mismo field id, asi que al etiquetar
        el registro la llave puede salir con cualquiera de ellos; si ninguna trae valor se
        lee directo del grupo de configuracion del rondin en Mongo.
        """
        candidatos = [record_couch.get('ubicacion_rondin')] + [
            bitacora_in_lkf.get(k) for k in ('incidente_location', 'ubicacion_recorrido', 'ubicacion', 'location')
        ]
        for valor in candidatos:
            valor = self.unlist(valor)
            if valor and isinstance(valor, str):
                return valor
        rondin_id = str(bitacora_in_lkf.get('_id', ''))
        if ObjectId.is_valid(rondin_id):
            doc = self.cr.find_one({'_id': ObjectId(rondin_id)}, {'answers': 1}) or {}
            grupo = (doc.get('answers') or {}).get(self.CONFIGURACION_RECORRIDOS_OBJ_ID, {}) or {}
            valor = self.unlist(grupo.get(self.f['ubicacion_recorrido'], ''))
            if valor and isinstance(valor, str):
                return valor
        return ''

    def completar_incidencias_bitacora(self, bitacora_in_lkf, incidencias_frescas, ubicacion=''):
        """
        Completa los registros de Bitacora de Incidencias que ya se crearon desde este
        rondin. El registro se crea en el primer sync, cuando los audios (y a veces las
        fotos) aun no se suben desde el telefono, y despues nadie lo volvia a tocar: se le
        agregan los archivos que ya tienen url y la ubicacion si quedo vacia.
        El id sale de la url que el propio sync guardo en el renglon del rondin.
        """
        frescas = {}
        for incidencia in incidencias_frescas:
            frescas.setdefault(self._incidencia_key(incidencia), incidencia)
        campos = (
            ('incidente_evidencia', self.incidence_fields['evidencia_incidencia']),
            ('incidente_documento', self.incidence_fields['documento_incidencia']),
        )
        for existente in bitacora_in_lkf.get('bitacora_rondin_incidencias', []):
            url = self.unlist(existente.get('url_incidencia_bitacora', '')) or ''
            incidencia_id = url.rstrip('/').rsplit('/', 1)[-1]
            fresca = frescas.get(self._incidencia_key(existente))
            if not fresca or not ObjectId.is_valid(incidencia_id):
                continue
            query = {'_id': ObjectId(incidencia_id), 'form_id': self.BITACORA_INCIDENCIAS, 'deleted_at': {'$exists': False}}
            doc = self.cr.find_one(query, {'answers': 1})
            if not doc:
                continue
            answers_doc = doc.get('answers') or {}
            sets = {}
            for campo_fresca, field_id in campos:
                actuales = answers_doc.get(field_id) or []
                urls = {a.get('file_url') for a in actuales}
                nuevos = [a for a in (fresca.get(campo_fresca) or []) if a.get('file_url') and a['file_url'] not in urls]
                if nuevos:
                    sets[f'answers.{field_id}'] = list(actuales) + nuevos
            if ubicacion:
                catalogo = answers_doc.get(self.incidence_fields['area_incidencia_catalog']) or {}
                if not self.unlist(catalogo.get(self.incidence_fields['ubicacion_incidencia'], '')):
                    sets[f"answers.{self.incidence_fields['area_incidencia_catalog']}.{self.incidence_fields['ubicacion_incidencia']}"] = ubicacion
            if sets:
                self.cr.update_one(query, {'$set': sets})

    def _url_registro_check(self, check):
        """
        URL del registro del check de area. Si el check ya es una fila existente de la
        bitacora (no trae _id) conserva la url guardada; nunca escribe '.../None'.
        """
        check_id = check.get('_id')
        if check_id:
            return f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{check_id}"
        previa = self.unlist(check.get('url_registro_rondin') or '')
        if isinstance(previa, str) and previa and not previa.rstrip('/').endswith('/None'):
            return previa
        return ''

    def bitacora_set_area_format(self, bitacora, check):
        """
        Formatea un resgistro con leyendas a el fromato que ocupa el grupo repetitvo de la bitacora de rondines
        Args:
            bitacora (json): El rondin que se esta trabaajndo
            check (json): El check del area
        Return
            res (json): El json con ids de cada set del grupo repetitivo del rondin
        """
        area_name = self.unlist(check.get('incidente_area') or check.get('note_booth', '?'))
        timezone_str = check.get('timezone') or self.user.get('timezone')
        fecha = (check.get('fecha_hora_inspeccion_area')
                 or check.get('fecha_inspeccion_area'))
        fecha_source = 'fecha_hora_inspeccion_area' if check.get('fecha_hora_inspeccion_area') else (
                       'fecha_inspeccion_area' if check.get('fecha_inspeccion_area') else None)
        if not fecha:
            raw_ts = check.get('created_at')
            if raw_ts:
                try:
                    target_tz = pytz.timezone(timezone_str)
                    dt_utc = datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=pytz.utc)
                    fecha = dt_utc.astimezone(target_tz).strftime("%Y-%m-%d %H:%M:%S")
                    fecha_source = f'created_at(UTC→{timezone_str})'
                except Exception as e:
                    fecha = raw_ts
                    fecha_source = f'created_at(raw, tz_error={e})'
        print(f"    [set_area_fmt] área={area_name!r}  fecha={fecha!r}  fuente={fecha_source}")
        res = self._lables_to_ids(check)
        res ={  self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID: {
                    self.mf['nombre_area']: area_name,
                    },
                self.f['fecha_inspeccion_area']: fecha,
                self.f['foto_evidencia_area_rondin']: check.get('foto_evidencia_area', []),
                self.f['comentario_area_rondin']: check.get('comentario_check_area', check.get('comentario_area_rondin', '')),
                self.f['url_registro_rondin']: self._url_registro_check(check),
            self.f['url_inspeccion_area_rondin']: (self.unlist(check.get('url_inspeccion') or check.get('url_inspeccion_area_rondin') or '')),
                self.f['duracion_traslado_area']: 0,
                }
        return res

    def build_check_area_metadata(self, data):
        """
        Arma el metadata (con answers) del check de area a partir del doc de CouchDB.
        """
        # metadata = self.lkf_api.get_metadata(form_id=self.CHECK_UBICACIONES)
        record = data.get('record',{})
        answers = {}
        metadata = self.lkf_api.get_metadata(form_id=self.CHECK_UBICACIONES) #TODO: Modularizar id
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de check area",
                    "Action": "create_check_area",
                    "File": "accesos/app.py"
                }
            },
        })
        # LinkaForm usa este id como _id de mongo, debe ser un ObjectId valido (24 hex)
        metadata.update({"id": str(self.get_valid_object_id(data.id))})
        if isinstance(data.get('geolocation'), dict):
            geo = self.parse_geolocation(data.get('geolocation'))
            if geo:
                metadata.update({'geolocation': geo})

        metadata['start_date'] = record.get('checked_at', data.get('created_at', metadata['start_timestamp']))
        metadata['start_timestamp'] = self.get_epoch(metadata['start_date'] )
        metadata['end_timestamp'] = self.get_epoch(data.get('updated_at', metadata['end_timestamp']))
        metadata['timezone'] = data.get('timezone') or  metadata.get('timezone') or self.user.get('timezone')
        print('revisar que ponga la fecha de inspeccion')
        if data.get('rondin_id'):
            rondin_id = data.get('rondin_id')
            answers[self.f['bitacora_rondin_url']] = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{rondin_id}"

        if record.get('inspeccion_record_id'):
            answers[self.f['url_inspeccion']] = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{record.get('inspeccion_record_id', '')}"

        if data.get('rondin_name'):
            rondin_name = data.get('rondin_name')
            answers[self.CONFIGURACION_RECORRIDOS_OBJ_ID] = {
                self.mf['nombre_del_recorrido']: rondin_name
            }
        #---Define Answers
        answers[self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID]={}
        answers[self.f['check_status']] = "continuar_siguiente_punto_de_inspección"
        answers[self.f['fecha_inspeccion_area']] = record.get('checked_at', data.get('created_at', metadata['start_timestamp']))
        for key, value in record.items():
            if key == 'tag_id':
                answers[self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID].update({
                    self.f['area_tag_id']: value,
                    self.Location.f['location']: [record.get('ubicacion', '')],
                    self.Location.f['area']: [record.get('area', '')],
                    self.f['tipo_de_area']: [record.get('tipo_de_area', '')],
                    self.f['area_foto']: [record.get('foto_del_area', '')],
                })
            elif key == 'evidencia_incidencia':
                answers[self.f['foto_evidencia_area']] = value
            elif key == 'documento_incidencia':
                answers[self.f['documento_check']] = value
            elif key == 'incidencias':
                incidencias = record.get('incidencias', [])
                if incidencias:
                    incidencias_list = []
                    for incidencia in incidencias:
                        item = {}
                        if incidencia.get('categoria'):
                            item = {self.LISTA_INCIDENCIAS_CAT_OBJ_ID: {
                                self.f['categoria']: incidencia.get('categoria', ''),
                                self.f['sub_categoria']: incidencia.get('sub_categoria', ''),
                                self.f['incidencia']: incidencia.get('incidente') or incidencia.get('incidencia') or incidencia.get('otro_incidente', ''),
                            }}
                        item.update({
                            self.f['incidente_open']: incidencia.get('incidente_open', ''),
                            self.f['comentario_incidente_bitacora']: incidencia.get('comentario', ''),
                            self.f['incidente_accion']: incidencia.get('accion', ''),
                            self.f['incidente_evidencia']: incidencia.get('evidencia', ''),
                            self.f['incidente_documento']: (incidencia.get('documento') or []) + (incidencia.get('audios') or []),
                        })
                        incidencias_list.append(item)
                    answers[self.f['grupo_incidencias_check']] = incidencias_list
            elif key == 'comentario_check_area':
                answers[self.f['comentario_check_area']] = value
            elif key == 'status_check_area':
                answers[self.f['check_status']] = value
            else:
                continue

        metadata.update({'answers':answers})
        return metadata

    def create_check_area(self, data):
        """
        Registra Area, realiza check de area
        """
        metadata = self.build_check_area_metadata(data)
        return self.lkf_api.post_forms_answers(metadata)

    def update_check_area(self, data):
        """
        Actualiza en Mongo el check de area que ya existe (mismo _id de CouchDB). La app
        sigue editando el check despues de un primer sync y volver a postear el mismo id
        solo regresa 'id no unico': sin esto la ultima version (incidencias, comentarios,
        fotos) nunca llegaba. Los grupos se reescriben completos, como en update_bitacora.
        """
        metadata = self.build_check_area_metadata(data)
        sets = {f'answers.{field_id}': value for field_id, value in metadata['answers'].items()}
        for key in ('end_timestamp', 'geolocation'):
            if key in metadata:
                sets[key] = metadata[key]
        res = self.cr.update_one(
            {'_id': ObjectId(metadata['id']), 'form_id': self.CHECK_UBICACIONES, 'deleted_at': {'$exists': False}},
            {'$set': sets}
        )
        return {'status_code': 202 if res.matched_count else 404, 'matched': res.matched_count}

    def build_inspeccion_metadata(self, data, form_id):
        record = data.get('record',{})
        answers = {}
        metadata = self.lkf_api.get_metadata(form_id=form_id)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": "Accesos",
                    "Process": "Creación de Inspeccion",
                    "Action": "create_inspeccion",
                    "File": "accesos/app.py"
                }
            },
        })
        if isinstance(data.get('geolocation'), dict):
            geo = self.parse_geolocation(data.get('geolocation'))
            if geo:
                metadata.update({'geolocation': geo})

        metadata['start_date'] = record.get('checked_at', data.get('created_at', metadata['start_timestamp']))
        metadata['start_timestamp'] = self.get_epoch(metadata['start_date'] )
        metadata['end_timestamp'] = self.get_epoch(data.get('updated_at', metadata['end_timestamp']))
        metadata['timezone'] = data.get('timezone') or  metadata.get('timezone') or self.user.get('timezone')

        ubicacion = record.get('ubicacion', '')
        area = record.get('area', '')
        inspeccion = record.get('inspeccion', '')

        answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID] = {
            self.mf['ubicacion']: ubicacion,
            self.mf['nombre_area']: area
        }
        comments = {}
        media = {}

        for item in inspeccion:
            field_id = item.get('field_id')
            value = item.get('valor', '')
            field_type = item.get('tipo', '')
            if field_type == 'checkbox':
                for idx, opt in enumerate(value) if isinstance(value, list) else []:
                    value[idx] = opt.lower().replace(' ', '_')
            elif field_type == 'radio':
                if value:
                    value = value.lower().replace(' ', '_')
            answers[field_id] = value
            answers[field_id] = value
            #sets comments
            comentario = item.get('comentario',[])
            if comentario:
                if type(comentario) == list:
                    comments[field_id] = [self.set_comment_metadata(x) for x in comentario]
                else:            
                    comments[field_id] = [self.set_comment_metadata(comentario), ]
            #sets media
            foto = item.get('foto',[])
            if foto:
                media[field_id] = [self.set_media_metadata(foto), ]

        metadata.update({'answers':answers})
        if comments:
            metadata.update({'comments':comments})
        if media:
            metadata.update({'media':media})

        return metadata

    def create_inspeccion(self, data, form_id):
        metadata = self.build_inspeccion_metadata(data, form_id)
        print('va a crear la inpseccion...')
        res = self.lkf_api.post_forms_answers(metadata)
        return res, metadata

    def update_inspeccion(self, inspeccion_id, data, form_id):
        """
        Re-sync de un check: actualiza la inspeccion ya creada en vez de crear otra por
        cada sync. Regresa metadata si la inspeccion existe, o None si hay que crearla.
        """
        if not ObjectId.is_valid(str(inspeccion_id)):
            return None
        # inspeccion_form_id viene de la app como string; en Mongo form_id es entero
        form_id_db = int(form_id) if str(form_id).isdigit() else form_id
        query = {'_id': ObjectId(inspeccion_id), 'form_id': form_id_db, 'deleted_at': {'$exists': False}}
        if not self.cr.find_one(query, {'_id': 1}):
            return None
        metadata = self.build_inspeccion_metadata(data, form_id)
        sets = {f'answers.{field_id}': value for field_id, value in metadata['answers'].items()}
        self.cr.update_one(query, {'$set': sets})
        return metadata

    def insert_images_and_comments_into_inspeccion(self, metadata, form_id, record_id):
        """
        Insert images and comments into inspeccion
        """
        media = metadata.get('media')
        comments = metadata.get('comments')
        if not media and not comments:
            return False

        query = {
            '_id': ObjectId(record_id),
            # inspeccion_form_id llega como string de la app; en Mongo form_id es entero
            'form_id': int(form_id) if str(form_id).isdigit() else form_id,
            'deleted_at': {'$exists': False}
        }
        # Primero se revisa que ya tenga el back guardado. media y comments son
        # {field_id: [entrada, ...]}, una entrada por usuario/fecha, asi que se
        # compara por campo y solo se agregan las entradas (por su `data`) que falten.
        current = self.cr.find_one(query, {'media': 1, 'comments': 1}) or {}
        push_fields = {}
        for key, sent in (('media', media), ('comments', comments)):
            for field_id, entries in (sent or {}).items():
                saved = (current.get(key) or {}).get(field_id) or []
                if isinstance(saved, dict):
                    saved = [saved]
                saved_data = [x.get('data') for x in saved]
                missing = [x for x in entries if x.get('data') not in saved_data]
                if missing:
                    push_fields[f'{key}.{field_id}'] = {'$each': missing}

        if not push_fields:
            print('inspeccion ya tiene media y comments, no se actualiza')
            return True

        update_db = self.cr.update_one(query, {'$push': push_fields})

        db_res = update_db.raw_result
        print('db_res_inspeccion=',db_res)
        update_ok = db_res.get('updatedExisting')
        if update_ok:
            return True
        return False

    def delete_rondines(self, records):
        status = {}
        answers = {}
        bad_items = []
        good_items = []

        if not records:
            return {'status_code': 400, 'type': 'error', 'msg': 'No records provided', 'data': {}}

        db_name = f'clave_{self.user_id}'
        # self.cr_db = self.get_couch_user_db(db_name)
        for item in records:
            _id = item.get('_id', None)
            _rev = item.get('_rev', None)

            if not _id or not _rev:
                bad_items.append(item)
                continue

            record = self.get_couch_record(_id=_id, _rev=_rev)

            if record.get('status_code') in [400, 404, 461, 462]:
                bad_items.append(item)
                continue

            good_items.append(_id)
            self.cr_db.delete(record)

        answers[self.f['estatus_del_recorrido']] = 'cancelado'
        if good_items:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=good_items)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                status = {'status_code': 200, 'type': 'success', 'msg': 'Rondines deleted successfully', 'data': {}}
            else:
                status = {'status_code': 400, 'type': 'error', 'msg': res, 'data': {}}
        if bad_items:
            status.update({'data': {'bad_items': bad_items, 'good_items': good_items}})
        return status

    def get_user_data(self, user_id):
        query = [{"$match": {
            "deleted_at": {"$exists": False},
            "form_id": 129958, #TODO: Modularizar id
            f"answers.{self.mf['id_usuario']}": user_id
        }},
        {"$limit": 1},
        {"$sort": {"created_at": -1}},
        {"$project": {
            "_id": 0,
            "id": f"$answers.{self.mf['id_usuario']}",
            "name": f"$answers.{self.mf['nombre_usuario']}",
            "email": f"$answers.{self.mf['email_visita_a']}",
        }}]
        reponse = self.format_cr(self.cr.aggregate(query))
        format_response = self.unlist(reponse)
        return format_response

    def reasignar_rondines(self, records, user_to_assign):
        status = {}
        answers = {}
        bad_items = []
        good_items = []

        user_id = user_to_assign.get('id', 0)
        name = user_to_assign.get('name', '')
        user_data = self.get_user_data(user_id=user_id)
        email = user_data.get('email', '')

        if not records:
            return {'status_code': 400, 'type': 'error', 'msg': 'No records provided', 'data': {}}

        db_name = f'clave_{self.user_id}'
        # self.cr_db = self.get_couch_user_db(db_name)
        for item in records:
            _id = item.get('_id', None)
            _rev = item.get('_rev', None)

            if not _id or not _rev:
                bad_items.append(item)
                continue

            record = self.get_couch_record(_id=_id, _rev=_rev)

            if record.get('status_code') in [400, 404, 461, 462]:
                bad_items.append(item)
                continue

            if record:
                good_items.append(_id)
                record['inbox'] = False
                record['status_user'] = 'deleted'
                record['status'] = 'received'
                self.cr_db.save(record)

        answers[self.USUARIOS_OBJ_ID] = {
            self.mf['nombre_usuario']: name,
            self.mf['id_usuario']: [user_id],
            self.mf['email_visita_a']: [email],
        }
        if good_items:
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=self.BITACORA_RONDINES, record_id=good_items)
            if res.get('status_code') == 201 or res.get('status_code') == 202:
                status = {'status_code': 200, 'type': 'success', 'msg': 'Rondines assigned successfully', 'data': {}}
            else:
                status = {'status_code': 400, 'type': 'error', 'msg': res, 'data': {}}
        if bad_items:
            status.update({'data': {'bad_items': bad_items, 'good_items': good_items}})
        return status

    def get_active_guards(self):
        query = [
            {"$match": {
                "deleted_at": {"$exists": False},
                "form_id": self.REGISTRO_ASISTENCIA,
                f"answers.{self.f['fecha_inicio_turno']}": {"$exists": True},
                f"answers.{self.f['fecha_cierre_turno']}": {"$exists": False},
            }},
            {"$project": {
                "_id": 0,
                **self.owner_fields(),
            }}
        ]
        response = self.format_cr(self.cr.aggregate(query))
        format_response = []
        if response:
            for item in response:
                new_item = {
                    'guard_id': item.get('created_by_id', 0),
                    'guard_name': item.get('created_by_name', ''),
                    'guard_email': item.get('created_by_email', ''),
                }
                format_response.append(new_item)
        response = {'status_code': 200, 'type': 'success', 'msg': 'Active guards retrieved successfully', 'data': format_response}
        return response

    ### revisar si esto no esta repitdio >>>

    def _process_single_check_record(self, record):
        record_id = record.get('record_id', None)

        # Filter file lists to ensure file_url exists
        file_keys = ['foto_del_area', 'evidencia_incidencia', 'documento_incidencia']
        for key in file_keys:
            if key in record and isinstance(record[key], list):
                record[key] = [
                    item for item in record[key]
                    if item.get('file_url')
                ]

        if 'incidencias' in record and isinstance(record['incidencias'], list):
            for incidencia in record['incidencias']:
                incidencia_file_keys = ['evidencia', 'documento']
                for key in incidencia_file_keys:
                    if key in incidencia and isinstance(incidencia[key], list):
                        incidencia[key] = [
                            item for item in incidencia[key]
                            if item.get('file_url')
                        ]

        response = {}
        try:
            response = self.create_check_area(record)
        except Exception as e:
            self.LKFException({'title': 'Error inesperado', 'msg': str(e)})

        if record_id:
            record = self.cr_db.get(record_id)
            if record:
                if response.get('status_code') in [200, 201, 202]:
                    record['status'] = 'received'
                    record['folio'] = response.get('json', {}).get('folio', '')
                    self.cr_db.save(record)
                else:
                    record['status'] = 'error'
                    record['last_error'] = response['json']['error']
                    self.cr_db.save(record)

    def create_checks_in_lkf(self, records):
        with ThreadPoolExecutor(max_workers=15) as executor:
            executor.map(self._process_single_check_record, records)

    ### revisar si esto no esta repitdio <<<

    def _process_attachment_upload(self, check_id, name, existing_urls, field_id=None):
        # Check if already uploaded
        """
        revisa si y ya existe la url, si no sube la foto a linkaform
        """
        current_url = existing_urls.get(name, '')
        if current_url and current_url.startswith('http'):
            return None

        attachment = self.cr_db.get_attachment(check_id, name)
        data = attachment.read()
        field_id = None
        if not field_id:
            if name.endswith('.png') or name.endswith('.jpg') or name.endswith('.jpeg'):
                field_id = self.f['foto_evidencia_area']
            else:
                field_id = self.f['documento_check']
        upload_image = self.upload_file_from_couchdb(data, name, self.CHECK_UBICACIONES, field_id)
        return upload_image

    def validate_areas_completadas(self, areas_completadas, areas_formateadas, data):
        """
        Actualiza data['record']['check_areas'] con el status correspondiente.

        Valida que cada area completada en CouchDB (móvil) esté correctamente
        reflejada en las areas formateadas para LKF.
        Si en el rondin de couchdb, esta como checkada y no esta en linkaform, la marca como not found
        Si esta en linkaform y en el rondin de couchdb, actualiza con el status de lkf
        Si esta nueva, pausada, o en progreso en el rondin... No espera q este en linkaform

        Args:
            areas_completadas (list): check_areas con status_check=completed de CouchDB
            areas_formateadas (list): answers[self.f['areas_del_rondin']] ya construido
            data (dict): documento raíz de CouchDB (se modifica in-place)
        Returns:
            data (dict): documento actualizado con status en cada check_area
        """
        # Construir set de nombres que sí quedaron en LKF
        # incidente_area puede ser list o str
        nombres_en_lkf = set()
        for area in areas_formateadas:
            nombre = area.get(self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID, {}).get(self.mf['nombre_area'])
            nombre = self.unlist(nombre)
            was_checked = area.get(self.f['fecha_inspeccion_area'])
            if nombre and was_checked:
                nombres_en_lkf.add(nombre)

        # Actualizar status en cada check_area de CouchDB
        check_area_ids = [x['check_area_id'] for x in data['record'].get('check_areas', []) if x['check_area_id']]
        check_areas_status = self.get_check_status(check_area_ids)
        for check_area in data['record'].get('check_areas', []):
            status_user = check_area.get('status_user',check_area.get('status_check'))
            check_area_id = check_area.get('check_area_id')
            nombre = check_area.get('area', '')

            if status_user == 'completed' and check_area_id not in check_area_ids:
                check_area['status'] = 'not_found'
            elif check_area_id in list(check_areas_status.keys()):
                check_area['status'] = check_areas_status[check_area_id]

        return data

    def get_check_status(self, check_id_list):
        records_rondin = self.cr_db.find({
                    "selector": {
                         "_id": {"$in": check_id_list}
                    },
                        "fields": ["_id","status"]
                })
        return {x['_id']:x.get('status') for x in records_rondin }

    def _ensure_date_str(self, value):
        """Convierte un valor a string de fecha 'YYYY-MM-DD HH:MM:SS'.
        Acepta: string ya formateado, epoch int/float, o None/vacío."""
        if not value:
            return ''
        if isinstance(value, (int, float)):
            try:
                return datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                return ''
        return str(value)

    def update_bitacora(self, bitacora_in_lkf, data, incidencia_for_rondin, checks_for_rondin):
        """
        Actualiza la bitacora de Rondines
        Args:
            incidencia_for_rondin: Incidencias  de Areas en Linkaform (mongodb)
            checks_for_rondin: Check de Areas en Linkaform (mongodb)
        """
        answers={}
        res = {}
        areas_list = []
        conf_recorrido = {}
        estatus_bitacora_in_couch = data.get('status_user', '')
        nuevas_incidencias_rondin = self.get_incidencias_nuevas_rondin(bitacora_in_lkf, incidencia_for_rondin)
        record_couch = data.get('record', {})
        ubicacion_rondin = self.get_ubicacion_rondin(record_couch, bitacora_in_lkf)
        # Solo se crea el registro en Bitacora de Incidencias si el recorrido lo tiene
        # activado (default apagado). Apagado, la incidencia queda unicamente en el
        # rondin y un supervisor la crea desde el detalle del rondin (crear_incidencia_desde_rondin).
        crear_automatico = self.get_crear_incidencias_automatico(record_couch.get('nombre_rondin', ''), ubicacion_rondin)
        for incidencia in (nuevas_incidencias_rondin if crear_automatico else []):
            if incidencia.get('url_incidencia_bitacora'):
                # Ya se creo en un intento previo de este mismo sync (reintento por 208)
                continue
            res_incidencia = self.create_incidencia_bitacora_from_rondin(
                incidencia, ubicacion=ubicacion_rondin, rondin_id=str(bitacora_in_lkf.get('_id', '')),
                origen=self.origen_rondin_label(record_couch.get('nombre_rondin', ''), bitacora_in_lkf.get('folio', '')))
            print('res_incidencia', res_incidencia)
            incidencia_id = res_incidencia.get('json', {}).get('id') or res_incidencia.get('json', {}).get('_id')
            if incidencia_id:
                incidencia['url_incidencia_bitacora'] = f"{self.settings.config.get('WEB_PROTOCOL','https')}://{self.settings.config.get('WEB_HOST','app.linkaform.com')}/#/records/detail/{incidencia_id}"
        self.completar_incidencias_bitacora(bitacora_in_lkf, incidencia_for_rondin, ubicacion_rondin)
        incidencias_list = self.format_incidencias_to_bitacora(bitacora_in_lkf, incidencia_for_rondin)
        answers[self.f['bitacora_rondin_incidencias']] = incidencias_list
        answers[self.f['hallazgos_inspeccion']] = self.get_hallazgos_from_checks(checks_for_rondin)

        # Va a iterar las areas acutales si existe el nombre de la area en el rondin
        # quiere decir que ya previamente se habia inspeccionado, se actualzia el area
        # y se quita de las areas nuevas
        print('updating bitacora')
        print('hay que revisar con gerardo como le hacemos si hay un error en una area')
        print('de donde toma el la info... del check del area o del check del rondin')
        print('cual va a ser el single source of true')

        bitacora_in_lkf['areas_del_rondin'] = bitacora_in_lkf.get('areas_del_rondin',[])

        for item in bitacora_in_lkf['areas_del_rondin']:
            nombre_area = item.get('incidente_area') or item.get('note_booth')
            if checks_for_rondin.get(nombre_area):
                item.update(checks_for_rondin.pop(nombre_area))

        areas_completadas = [
                area for area in data['record'].get('check_areas', [])
                if area.get('status_check') == 'completed'
            ]
       # Despues de quitar las areas existentes, agrega las areas nuevas
        for nombre_area, new_item in checks_for_rondin.items():
            bitacora_in_lkf['areas_del_rondin'].append(new_item)

        # Acomoda los checks (sets del grupo) por orden cronologico
        bitacora_in_lkf['areas_del_rondin'] = sorted(
            bitacora_in_lkf['areas_del_rondin'],
            key=lambda x: x.get('fecha_hora_inspeccion_area') or 'zzzz'
        )


        for key, value in bitacora_in_lkf.items():
            if key == 'new_user_complete_name':
                answers[self.USUARIOS_OBJ_ID] = {
                    self.f['new_user_complete_name']: value,
                    self.f['new_user_id']: [self.user['user_id']],
                    self.f['new_user_email']: [self.user['email']]
                }
            elif key == 'fecha_programacion':
                answers[self.f['fecha_programacion']] = self._ensure_date_str(value)
            elif key == 'fecha_inicio_rondin':
                answers[self.f['fecha_inicio_rondin']] = self._ensure_date_str(value)
                print(f"    [update_bitacora] fecha_inicio_rondin raw={value!r} → '{answers[self.f['fecha_inicio_rondin']]!r}'")
            elif key == 'fecha_fin_rondin':
                answers[self.f['fecha_fin_rondin']] = self._ensure_date_str(value)
            elif key == 'estatus_del_recorrido' and value:
                answers[self.f['estatus_del_recorrido']] = value
            elif key in ('ubicacion', 'incidente_location'):
                conf_recorrido.update({
                    self.f['ubicacion_recorrido']: value
                })
            elif key == 'nombre_del_recorrido':
                conf_recorrido.update({
                    self.f['nombre_del_recorrido']: value
                })
            elif key == 'estatus_del_recorrido':
                answers[self.f['estatus_del_recorrido']] = value
            elif key == 'areas_del_rondin':
                answers[self.f['areas_del_rondin']] = [ self.bitacora_set_area_format(bitacora_in_lkf, check) for check in value ]
                # new_item = self.bitacora_set_area_format(bitacora_in_lkf, check)
                # for item in value:


        # Validar contra lo que el móvil reporta como completado
        data = self.validate_areas_completadas(
            areas_completadas=areas_completadas,
            areas_formateadas=answers[self.f['areas_del_rondin']],
            data=data
        )
        print('data rondin_id', data.get('_id'))
        if estatus_bitacora_in_couch == 'in_progress':
            answers[self.f['estatus_del_recorrido']] = 'en_proceso'
        elif estatus_bitacora_in_couch == 'completed':
            answers[self.f['estatus_del_recorrido']] = 'realizado'
        elif estatus_bitacora_in_couch == 'cancel':
            answers[self.f['estatus_del_recorrido']] = 'cancelado'
        else:
            # Sin señal explícita del couch (p.ej. sync disparado solo por un check de
            # área, sin el documento 'rondin' -- Stage 3 de sync_records). No asumir que
            # terminó solo porque llegó un check: sigue en_proceso hasta que todas las
            # áreas tengan fecha de inspección.
            areas_formateadas = answers.get(self.f['areas_del_rondin'], [])
            todas_checadas = bool(areas_formateadas) and all(a.get(self.f['fecha_inspeccion_area']) for a in areas_formateadas)
            answers[self.f['estatus_del_recorrido']] = 'realizado' if todas_checadas else 'en_proceso'

        # El catalogo de recorrido exige 'Nombre de Grupo'. Si el registro ya lo trae se
        # reenvia junto con el resto; si no, no se toca el catalogo (el registro ya lo
        # tiene desde su creacion) para no provocar un 400 por campo requerido.
        grupo_key = self.mf.get('nombre_grupo', '638a9ab3616398d2e392a9fa')
        nombre_grupo = bitacora_in_lkf.get('nombre_grupo') or bitacora_in_lkf.get('grupo_asignado')
        if nombre_grupo:
            conf_recorrido[grupo_key] = nombre_grupo
        if nombre_grupo:
            answers[self.CONFIGURACION_RECORRIDOS_OBJ_ID] = conf_recorrido
        # Fechas capturadas en la app (hora local): el rondin de CouchDB manda sobre las que
        # la bitacora derivo de los checks.
        if estatus_bitacora_in_couch in ('in_progress', 'completed') and record_couch.get('fecha_inicio'):
            answers[self.f['fecha_inicio_rondin']] = self._ensure_date_str(record_couch['fecha_inicio'])
        if estatus_bitacora_in_couch == 'completed' and record_couch.get('fecha_finalizacion'):
            answers[self.f['fecha_fin_rondin']] = self._ensure_date_str(record_couch['fecha_finalizacion'])
        if not answers.get(self.f['fecha_inicio_rondin']):
            primer_check = next(
                (a for a in answers.get(self.f['areas_del_rondin'], []) if a.get(self.f['fecha_inspeccion_area'])),
                None
            )
            answers[self.f['fecha_inicio_rondin']] = (
                primer_check.get(self.f['fecha_inspeccion_area']) if primer_check
                else data.get('record', {}).get('fecha_inicio', '')
            )

        if (answers.get(self.f['estatus_del_recorrido']) in ('realizado', 'cerrado')
                and not answers.get(self.f['fecha_fin_rondin'])):
            ultimo_check = next(
                (a for a in reversed(answers.get(self.f['areas_del_rondin'], [])) if a.get(self.f['fecha_inspeccion_area'])),
                None
            )
            answers[self.f['fecha_fin_rondin']] = (
                ultimo_check.get(self.f['fecha_inspeccion_area']) if ultimo_check
                else data.get('record', {}).get('fecha_finalizacion', '')
            )

        # Métricas del rondín (duración total, % de avance, áreas inspeccionadas y
        # duración de traslado entre áreas). Antes las calculaba el before-trigger
        # bitacora_rondines.py, pero ese trigger generaba una versión nueva del
        # registro en cada guardado, así que se calculan aquí directamente.
        areas_para_metricas = answers.get(self.f['areas_del_rondin'], [])
        areas_con_fecha = sorted(
            (
                (self.date_2_epoch(a.get(self.f['fecha_inspeccion_area'])), a)
                for a in areas_para_metricas
                if self.date_2_epoch(a.get(self.f['fecha_inspeccion_area']))
            ),
            key=lambda x: x[0]
        )
        if areas_con_fecha:
            fecha_inicio_epoch = self.date_2_epoch(answers.get(self.f['fecha_inicio_rondin'])) or areas_con_fecha[0][0]
            first_epoch = areas_con_fecha[0][0]
            for epoch, area in areas_con_fecha:
                area[self.f['duracion_traslado_area']] = round((epoch - first_epoch) / 60, 2)
            fecha_final_epoch = areas_con_fecha[-1][0]
            if answers.get(self.f['estatus_del_recorrido']) in ('realizado', 'cerrado'):
                fecha_final_epoch = self.date_2_epoch(answers.get(self.f['fecha_fin_rondin'])) or fecha_final_epoch
            cantidad_inspeccionadas = len(areas_con_fecha)
            answers[self.f['duracion_rondin']] = round((fecha_final_epoch - fecha_inicio_epoch) / 60, 2)
            answers[self.f['porcentaje_obtenido_bitacora']] = str(round((cantidad_inspeccionadas / len(areas_para_metricas)) * 100, 2)) + '%'
            answers[self.f['cantidad_areas_inspeccionadas']] = f"{cantidad_inspeccionadas}/{len(areas_para_metricas)}"

        comentarios_in_couch = data.get('record', {}).get('comentarios_rondin', [])
        comentarios_in_lkf = bitacora_in_lkf.get('grupo_comentarios_generales', [])
        f_evid = self.f.get('grupo_comentarios_generales_evidencia')
        f_doc = self.f.get('grupo_comentarios_generales_documento')

        def _files(lst):
            return [i for i in (lst or []) if isinstance(i, dict) and i.get('file_url')]

        def _row(fecha, texto, evidencia=None, documento=None):
            row = {
                self.f['grupo_comentarios_generales_fecha']: fecha,
                self.f['grupo_comentarios_generales_texto']: texto,
            }
            if f_evid and evidencia:
                row[f_evid] = evidencia
            if f_doc and documento:
                row[f_doc] = documento
            return row

        # En couch la multimedia que no es imagen (audios, videos, etc.) viene en
        # 'audios' / 'documento'; en LinkaForm todo eso va al campo Documentos.
        couch_por_clave = {}
        for comentario in comentarios_in_couch:
            clave = (comentario.get('fecha', ''), comentario.get('texto', ''))
            couch_por_clave[clave] = (
                _files(comentario.get('evidencia')) + _files(comentario.get('fotos')),
                _files(comentario.get('documento')) + _files(comentario.get('audios')),
            )

        comentarios_existentes = set()
        comentarios_finales = []

        for comentario in comentarios_in_lkf:
            fecha = comentario.get('grupo_comentarios_generales_fecha', '')
            texto = comentario.get('grupo_comentarios_generales_texto', '')
            comentarios_existentes.add((fecha, texto))
            evidencia = comentario.get('grupo_comentarios_generales_evidencia') or couch_por_clave.get((fecha, texto), ([], []))[0]
            documento = comentario.get('grupo_comentarios_generales_documento') or couch_por_clave.get((fecha, texto), ([], []))[1]
            comentarios_finales.append(_row(fecha, texto, evidencia, documento))

        for comentario in comentarios_in_couch:
            fecha = comentario.get('fecha', '')
            texto = comentario.get('texto', '')

            if (fecha, texto) not in comentarios_existentes:
                evidencia, documento = couch_por_clave[(fecha, texto)]
                comentarios_finales.append(_row(fecha, texto, evidencia, documento))
                comentarios_existentes.add((fecha, texto))

        answers[self.f['grupo_comentarios_generales']] = comentarios_finales
        if answers:
            record_id = bitacora_in_lkf.get('_id')
            # areas_del_rondin, bitacora_rondin_incidencias y grupo_comentarios_generales se
            # reconstruyen completos en cada sync (no son ediciones incrementales a filas
            # existentes), así que se escriben directo a Mongo en vez de patch_multi_record:
            # ese método espera un diccionario indexado por posición para grupos, y con un
            # rebuild completo eso solo inserta filas nuevas y duplicaría el grupo en cada
            # guardado (mismo criterio que el desglose de bitácora de transportistas).
            grupos_completos = {}
            for grupo_field in (self.f['areas_del_rondin'], self.f['bitacora_rondin_incidencias'], self.f['grupo_comentarios_generales'], self.f['hallazgos_inspeccion']):
                if grupo_field in answers:
                    grupos_completos[f'answers.{grupo_field}'] = answers.pop(grupo_field)
            if grupos_completos:
                self.cr.update_one(
                    {'_id': ObjectId(record_id), 'form_id': self.BITACORA_RONDINES, 'deleted_at': {'$exists': False}},
                    {'$set': grupos_completos}
                )

            # patch_multi_record actualiza el resto de los campos (no repetitivos) en su
            # lugar por _id, sin crear una nueva versión/registro en LinkaForm (a diferencia
            # de patch_forms_answers, que reescribe el documento completo y genera un nuevo
            # _id en cada llamada).
            res = {'status_code': 202} if not answers else self.lkf_api.patch_multi_record(
                answers=answers,
                form_id=self.BITACORA_RONDINES,
                record_id=[record_id]
            )
            print('res',res)
            if res.get('status_code') in (201, 202):
                # Un rondin completado no se cierra (received) mientras falten check_area
                # que la app ya marco como checados pero que aun no llegan/procesan: se deja
                # en 'synced' para que el siguiente sync lo reconstruya con el check tardio.
                pendientes = self.get_check_areas_pendientes(data)
                if pendientes and not self.rondin_pendientes_vencidos(data):
                    data['status'] = 'synced'
                    data['pending_check_areas'] = pendientes
                    print(f"    [update_bitacora] rondin {data.get('_id')} queda synced, faltan check_area: {pendientes}")
                else:
                    data['status'] = 'received'
                    if pendientes:
                        data['pending_check_areas'] = pendientes  # vencido: se cierra y queda el rastro
                    else:
                        data.pop('pending_check_areas', None)
                data['inbox'] = False
                for k in ('last_error', 'missing_fields', 'error_status_code'):
                    data.pop(k, None)
                self.cr_db.save(data)
        return res

    # Horas que un rondin completado espera a sus check_area antes de cerrarse sin ellos
    PENDING_CHECKS_MAX_HOURS = 24

    def get_check_areas_pendientes(self, data):
        """
        Areas que el rondin de CouchDB reporta como checadas pero cuyo check_area todavia
        no esta 'received' (no ha replicado desde la app, o no se ha procesado).
        Solo aplica a rondines completados; en progreso/pausa los checks llegan solos.
        """
        if data.get('status_user') != 'completed':
            return []
        pendientes = []
        for check_area in data.get('record', {}).get('check_areas', []):
            if not check_area.get('checked') or not check_area.get('check_area_id'):
                continue
            if check_area.get('status') not in ('received', 'error', 'not_found'):
                pendientes.append(check_area.get('area', check_area.get('check_area_id')))
        return pendientes

    def rondin_pendientes_vencidos(self, data):
        """True si el rondin lleva mas de PENDING_CHECKS_MAX_HOURS esperando check_area."""
        updated_at = data.get('updated_at')
        try:
            return (time_module.time() - float(updated_at)) > self.PENDING_CHECKS_MAX_HOURS * 3600
        except (TypeError, ValueError):
            return False

    def update_bitacora_with_retry(self, bitacora_in_lkf, data, incidencia_for_rondin, checks_for_rondin, max_retries=5, base_wait=2):
        """
        Reintenta update_bitacora en caso de error 208 (registro ocupado).
        - base_wait: espera inicial en segundos antes del primer intento
        - Backoff exponencial + jitter en cada reintento
        """
        for attempt in range(max_retries):
            # Espera antes de cada intento (incluyendo el primero)
            wait = base_wait * (2 ** attempt) + random.uniform(0, 1)
            wait = .1
            print('cambiar TODO BORRAR EL WAIT.1')
            print(f'Esperando {wait:.1f}s antes del intento {attempt + 1}/{max_retries}...')
            time_module.sleep(wait)

            response = self.update_bitacora(bitacora_in_lkf, data, incidencia_for_rondin, checks_for_rondin)

            if response.get('status_code') == 208:
                print(f'Registro ocupado (208), reintentando...')
                continue

            # Cualquier otra respuesta (éxito o error diferente) se retorna directo
            return response

        return {'status_code': 408, 'type': 'error', 'msg': 'Max retries exceeded after 208 conflicts', 'data': {}}

    def sync_incidence_to_lkf(self, record):
        status = {}
        record_id = record.pop('_id', None)
        record = record.get('record', {})
        folio = self.get_folio_incidencia(record_id)
        payload = {k: record[k] for k in self.incidence_filter.keys() if k in record}

        if isinstance(record, dict) and 'status_code' in record:
            return record
        elif isinstance(record, dict) and folio:
            folio = folio.get('folio', '')
            response = self.update_incidence(payload, folio)
        else:
            payload.update({'record_id': record_id})
            response = self.create_incidence(payload)

        record = self.cr_db.get(record_id)
        if response.get('status_code') in [200, 201, 202]:
            record['status'] = 'synced'
            record['updated_at'] = self.today_str( date_format='datetime')
            self.cr_db.save(record)
            status = {'status_code': 200, 'type': 'success', 'msg': 'Record synced successfully', 'data': {}}
        else:
            record['last_error'] = record.get('json',{}).get('error','Error 1250 al sincronizar incidencia')
            record['status'] = 'error'
            record['updated_at'] = self.today_str( date_format='datetime')
            self.cr_db.save(record)
            status = {'status_code': 400, 'type': 'error', 'msg': response, 'data': {}}
        return status

    def _handle_result(self, res, _id):
        """Registra el resultado de una operación y retorna True/False."""
        if res.get('status_code') not in (200, 201, 202, 208):
            with self.results_lock:
                self.results["failed"] += 1
                self.results["errors"].append({"id": _id, "error": res.get('msg')})
            return False
        with self.results_lock:
            self.results["success"] += 1
        return True

    def is_valid_url(self, value):
        return isinstance(value, str) and value.startswith('http')

    def get_extension(self, filename):
        return os.path.splitext(filename or '')[1].lower()

    def infer_field_id(self, filename):
        ext = self.get_extension(filename)
        if ext in self.IMAGE_EXTENSIONS:
            return self.f['foto_evidencia_area']
        return self.f['documento_check']

    def find_pending_media_nodes(self, node, found=None, path='record'):
        """
        Recorre recursivamente dicts/lists y encuentra diccionarios que:
        - tengan file_path
        - no tengan file_url válido
        Regresa una lista con referencias al nodo original.
        """
        if found is None:
            found = []

        if isinstance(node, dict):
            has_file_path = bool(node.get('file_path'))
            has_valid_url = self.is_valid_url(node.get('file_url', ''))

            if has_file_path and not has_valid_url:
                found.append({
                    'node': node,
                    'path': path
                })

            for key, value in node.items():
                self.find_pending_media_nodes(value, found, f'{path}.{key}')

        elif isinstance(node, list):
            for idx, item in enumerate(node):
                self.find_pending_media_nodes(item, found, f'{path}[{idx}]')
        return found

    def _process_attachment_upload_universal(self, doc_id, media_node):
        """
        media_node es el diccionario original dentro de record.
        Si encuentra attachment en CouchDB, lo sube a LKF y actualiza el mismo dict.
        """
        attachment_name = media_node.get('name') or media_node.get('file_name')
        file_url = media_node.get('file_url', '')
        file_path = media_node.get('file_path', '')

        if not attachment_name:
            return {
                'success': False,
                'error': 'No se encontró name ni file_name',
                'node': media_node
            }

        if self.is_valid_url(file_url):
            return {
                'success': True,
                'skipped': True,
                'reason': 'Ya tenía file_url',
                'node': media_node
            }

        # try:
        if True:
            attachment = self.cr_db.get_attachment(doc_id, attachment_name)
            if not attachment:
                return {
                    'success': False,
                    'error': f'No se encontró attachment en CouchDB: {attachment_name}',
                    'node': media_node
                }

            data = attachment.read()
            field_id = self.infer_field_id(attachment_name)

            upload_result = self.upload_file_from_couchdb(
                data,
                attachment_name,
                self.CHECK_UBICACIONES,
                field_id
            )

            if upload_result.get('error'):
                return {
                    'success': False,
                    'error': upload_result['error'],
                    'node': media_node
                }

            # Actualiza el mismo nodo dentro de record
            media_node['file_name'] = upload_result.get('file_name', attachment_name)
            media_node['file_url'] = upload_result.get('file_url', '')
            return {
                'success': True,
                'file_name': media_node['file_name'],
                'file_url': media_node['file_url'],
                'file_path': file_path,
                'node': media_node
            }

        # except Exception as e:
        #     return {
        #         'success': False,
        #         'error': str(e),
        #         'node': media_node
        #     }

    def do_attachments(self, record):
        """
        Sube todos los attachments que se le pasen a Linkaform utilizando hilos
        """
        media = []
        pending_nodes = self.find_pending_media_nodes(record.get('record'))
        if not pending_nodes:
            return {
                'updated_record': record,
                'uploaded': [],
                'errors': [],
                'total_found': 0
            }
        uploaded = []
        errors = []

        max_workers = 30
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(self._process_attachment_upload_universal, record['_id'], item['node'])
                for item in pending_nodes
            ]

            for future in as_completed(futures):
                result = future.result()
                if result.get('success'):
                    if not result.get('skipped'):
                        uploaded.append(result)
                else:
                    errors.append(result)

        print('pending_nodes', pending_nodes)
        return {
            'updated_record': record,
            'uploaded': uploaded,
            'errors': errors,
            'total_found': len(pending_nodes)
        }

    def get_area_model(self, record):
        """
        Traduce un record de CouchDB al formato answers de LKF.
        record['record'] contiene los datos del área capturada en la app.
        """
        attachments_result = self.do_attachments(record)
        if attachments_result.get('updated_record'):
            record = attachments_result['updated_record']

        data = record.get('record', {})
        rec_id = record['_id']

        nombre_area =  data.get('incidente_area')
        area_catalogo =  data.get('area_catalogo')
        if not nombre_area and not area_catalogo:
            return {"error":"Nombre de Area Requerido"}

        answers = {}
        # Catálogo de ubicación
        answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID] = {
            self.f['location'] : data.get('incidente_location', ''),
        }
        if area_catalogo:
            answers[self.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID].update({self.f['nombre_area'] : area_catalogo})

        # Nombre de Area
        answers[self.configuracion_area['nombre_nueva_area']] = nombre_area

        # Catalogo tipo de area
        answers[self.TIPO_AREA_OBJ_ID] = {
            self.f['tipo_de_area'] : data.get('tipo_area', ''),
            }

        existing_urls = {} #obtener las existntes

        #foto del area
        answers[self.configuracion_area['foto_area']] = data.get('area_foto',[])

        #TagId
        answers[self.configuracion_area['tag_id']] = data.get('area_tag_id', '')

        # Comentario del área
        answers[self.configuracion_area['comentarios']] = data.get('comentario', '')

        return answers

    def get_record_ubicacion(self, ubicacion=None, area=None, tag_id_area=None, record_id=None, ignore_case=False):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.AREAS_DE_LAS_UBICACIONES,
        }
        if record_id:
            match_query.update({'_id': self.get_valid_object_id(record_id)})
        if ubicacion:
            match_query.update({
            f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.configuracion_area['ubicacion']}": ubicacion
            })
        if area:
            match_query.update({
            f"answers.{self.configuracion_area['area']}": self._filtro_nombre_area(area, ignore_case)
            })
        if tag_id_area:
            match_query.update({
                f"answers.{self.area_update['tag_id_area']}": tag_id_area
            })

        query = [
            {'$match': match_query },
            {'$project': {
                'folio': {'$ifNull': ['$folio', '']},
                '_id': 1,
                'ubicacion': f"$answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.configuracion_area['ubicacion']}",
                'area': f"$answers.{self.configuracion_area['area']}",
                'tag_id_area': {'$ifNull': [f"$answers.{self.area_update['tag_id_area']}", '']},
                'foto_area': {'$ifNull': [f"$answers.{self.area_update['foto_area']}", []]},
                'tipo_area': f"$answers.{self.TIPO_AREA_OBJ_ID}.{self.area_update['tipo_area']}",
                'nombre_direccion': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['nombre_direccion']}",
                'pais_area': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['pais_area']}",
                'ciudad_area': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['ciudad_area']}",
                'colonia_area': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['colonia_area']}",
                'direccion_area': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['direccion_area']}",
                'geolocalizacion_area': f"$answers.{self.CONTACTO_CAT_OBJ_ID}.{self.area_update['geolocalizacion_area']}",
                'geolocation_especific': f"$answers.{self.area_update['geolocalizacion_area_ubicacion']}",
                'estatus_area': f"$answers.{self.area_update['estatus_area']}",
                'estatus': f"$answers.{self.area_update['estatus']}",
                'qr_area': f"$answers.{self.area_update['qr_area']}"
            }},
            {'$limit': 1},
            {'$sort':{'folio':-1}},
        ]
        res = self.format_cr(self.cr.aggregate(query))
        res = self.unlist(res)
        return res

    def update_area(self, data, record_id=None):
        """
        Actualiza un area de "Areas de las Ubicaciones". Por default la busca por
        ubicacion+nombre; con record_id la busca por _id, lo que permite renombrarla
        (el nombre nuevo llega en data['nombre_nueva_area']).
        """
        ubicacion = data.get('ubicacion', '')
        area = data.get('area', '')
        if not ubicacion:
            return {'status_code': 400, 'type': 'error', 'msg': 'La ubicacion no puede estar vacia.', 'data': {}}
        if record_id:
            area_ubicacion_data = self.get_record_ubicacion(record_id=record_id)
        else:
            area_ubicacion_data = self.get_record_ubicacion(ubicacion=ubicacion, area=area)
        if not area_ubicacion_data:
            return {'status_code': 400, 'type': 'error', 'msg': 'No se encontro el area especificada.', 'data': {}}
        folio = area_ubicacion_data.get('folio', '')
        record_id = area_ubicacion_data.get('_id', '')

        answers={}
        geolocation_especific = {
            'latitude': area_ubicacion_data.get('latitude'),
            'longitude': area_ubicacion_data.get('longitude')
        }

        for key, value in area_ubicacion_data.items():
            if key == 'area':
                if record_id:
                    value = data.get('nombre_nueva_area') or value
                answers[self.configuracion_area['area']] = value # type: ignore
            elif key == 'ubicacion':
                answers[self.UBICACIONES_CAT_OBJ_ID] = {
                    self.configuracion_area['ubicacion']: value, # type: ignore
                }
            elif key == 'tipo_area':
                # editable: si data trae un tipo_de_area nuevo, reemplaza el existente
                answers[self.TIPO_AREA_OBJ_ID] = {
                    self.area_update['tipo_area']: data.get('tipo_de_area') or value
                }
            elif key == 'nombre_direccion':
                answers[self.CONTACTO_CAT_OBJ_ID] = {
                    self.area_update['nombre_direccion']: value,
                    self.area_update['pais_area']: area_ubicacion_data.get('pais_area', []),
                    self.area_update['ciudad_area']: area_ubicacion_data.get('ciudad_area', []),
                    self.area_update['direccion_area']: area_ubicacion_data.get('direccion_area', []),
                    self.area_update['geolocalizacion_area']: area_ubicacion_data.get('geolocalizacion_area', [])
                }
            elif key == 'estatus_area':
                answers[self.area_update['estatus_area']] = value
            elif key == 'estatus':
                answers[self.area_update['estatus']] = value
            elif key == 'tag_id_area':
                answers[self.area_update['tag_id_area']] = data.get('qr_area') or value
            elif key == 'qr_area':
                answers[self.area_update['qr_area']] = value
            elif key == 'foto_area':
                answers[self.area_update['foto_area']] = data.get('foto_area') or value
            elif key == 'latitude' or key == 'longitude':
                answers[self.area_update['geolocalizacion_area_ubicacion']] = geolocation_especific # type: ignore
            else:
                pass

        metadata = self.lkf_api.get_metadata(form_id=self.AREAS_DE_LAS_UBICACIONES)
        #! Si la app mando ubicacion nueva, reemplaza la del area.
        geo_nueva = self.parse_geolocation(getattr(self, 'geolocation_area', None))
        if geo_nueva:
            answers[self.area_update['geolocalizacion_area_ubicacion']] = {'latitude': geo_nueva[0], 'longitude': geo_nueva[1]} # type: ignore
            metadata['geolocation'] = geo_nueva
        metadata.update({
            'properties': {
                "device_properties":{
                    "System": "Addons",
                    "Process":"Actualizacion de Area",
                    "Action":'update_area',
                    "File": "accesos/app.py"
                }
            },
            'answers': answers,
            '_id': record_id
        })
        response = self.net.patch_forms_answers(metadata)
        return response

    def get_contact_details(self, direccion):
        selector = {}

        selector.update({
            f"answers.{self.area_update['nombre_direccion']}": direccion, # type: ignore
        })

        fields = [
            "_id",
            f"answers.{self.area_update['nombre_direccion']}", # type: ignore
            f"answers.{self.area_update['pais_area']}",
            f"answers.{self.area_update['direccion_area']}",
            f"answers.{self.area_update['colonia_area']}",
            f"answers.{self.area_update['geolocalizacion_area']}",
            f"answers.{self.area_update['ciudad_area']}",
        ]

        mango_query = {
            "selector": selector,
            "fields": fields,
            "limit": 1,
        }
        res = self.lkf_api.search_catalog(131890, mango_query)
        res = self.unlist(res)
        if res:
            res.pop('_id', None)
            res.pop('_rev', None)
            res.pop('created_at', None)
            res.pop('updated_at', None)
        return res if res else {}

    @staticmethod
    def _filtro_nombre_area(area, ignore_case=False):
        """
        Filtro de Mongo para el nombre del area. Con ignore_case compara sin importar
        mayusculas ni espacios de las orillas ("Cepillado" == " CEPILLADO ").
        """
        if not ignore_case or not isinstance(area, str):
            return area
        return {'$regex': r'^\s*' + re.escape(area.strip()) + r'\s*$', '$options': 'i'}

    def exists_area(self, ubicacion, area, ignore_case=False):
        query = [
            {'$match': {
                "deleted_at":{"$exists":False},
                "form_id": self.AREAS_DE_LAS_UBICACIONES,
                f"answers.{self.UBICACIONES_CAT_OBJ_ID}.{self.configuracion_area['ubicacion']}": ubicacion,
                f"answers.{self.configuracion_area['area']}": self._filtro_nombre_area(area, ignore_case)
            }},
            {'$project': {
                '_id': 1,
            }},
            {'$limit': 1},
        ]
        res = self.format_cr(self.cr.aggregate(query))
        return True if res else False

    def create_new_area(self, data, force_id=None):
        ubicacion = data.get('ubicacion', {})
        nombre_area = data.get('nombre_nueva_area', '')
        # Si ya existe es error, no exito: antes regresaba 208 y el doc de la app quedaba
        # como sincronizado sin que se creara nada.
        if self.exists_area(ubicacion, nombre_area, ignore_case=True):
            return {'status_code': 400, 'type': 'error', 'msg': f'Ya existe un area "{nombre_area}" en {ubicacion}', 'data': {}}
        contact_details = self.get_contact_details(data.get('ubicacion', {}))
        answers = {
            self.mf['nombre_area']: data.get('nombre_nueva_area'),
            self.f['area_foto']: data.get('foto_area'),
            self.f['area_tag_id']: data.get('qr_area'),
            self.Location.UBICACIONES_CAT_OBJ_ID: {
                self.mf['nombre_ubicacion_salida']: data.get('ubicacion', ''),
            },
            self.Location.TIPO_AREA_OBJ_ID: {
                self.area_update['tipo_area']: data.get('tipo_de_area', '')
            },
            self.area_update['geolocalizacion_area_ubicacion']: getattr(self, 'geolocation_area', {}) or {},
            self.CONTACTO_CAT_OBJ_ID: contact_details,
            self.area_update['estatus']: 'activa',
            self.area_update['estatus_area']: 'disponible',
        }
        response = self.create_register(
            module='Accesos',
            process='Creacion de una area',
            action='config_area',
            file='accesos/app.py',
            form_id=self.AREAS_DE_LAS_UBICACIONES,
            answers=answers,
            force_id=force_id,
        )

        return response

    def create_register(self, module: str, process: str, action: str, file: str, form_id: int, answers: dict, force_id=None):
        """Crea un registro en Linkaform con los metadatos y respuestas proporcionadas.

        Args:
            module (str): El nombre del módulo que está ejecutando la acción.
            process (str): El nombre del proceso que se está ejecutando.
            action (str): El nombre del script que se está ejecutando.
            file (str): La ruta del archivo donde se encuentra el app del modulo utilizado(Ej. jit/app.py).
            form_id (str): El ID de la forma en Linkaform.
            answers (dict): El diccionario de respuestas ya formateado.
            force_id: si se proporciona, se usa como _id del registro nuevo en Mongo.

        Returns:
            response: La respuesta de la API de Linkaform al crear el registro.
        """
        metadata = self.lkf_api.get_metadata(form_id=form_id)
        if hasattr(self, 'geolocation_area'):
            if isinstance(self.geolocation_area, dict):
                metadata['geolocation'] = [ self.geolocation_area.get('latitude',0),self.geolocation_area.get('longitude',0) ]
            elif isinstance(self.geolocation_area, list):
                metadata['geolocation'] = self.geolocation_area

        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Script",
                    "Module": module,
                    "Process": process,
                    "Action": action,
                    "File": file
                }
            },
        })
        if force_id:
            metadata.update({'id': str(self.get_valid_object_id(force_id))})
        metadata.update({'answers':answers})
        response = self.lkf_api.post_forms_answers(metadata)
        return response

    def config_area(self, record):
        """
        Sincroniza un area capturada offline (CouchDB) directo contra "Areas de las
        Ubicaciones" -- ya no pasa por "Configuracion de Area" (esa forma solo disparaba,
        via workflow nativo, el mismo update_area.py que ahora se llama aqui directo).
        """
        if not record:
            return {'status_code': 400, 'type': 'error', 'msg': 'No record provided', 'data': {}}

        _id = record.id
        _rev = record.rev

        if not _id or not _rev:
            return {'status_code': 400, 'type': 'error', 'msg': 'Missing _id or _rev', 'data': {}}

        data_couch = record.get('record', {})
        ubicacion = data_couch.get('incidente_location', '')
        # La app manda el nombre siempre bajo 'incidente_area', sin importar si el toggle
        # "Existe en catalogo?" esta en Si o en No -- 'area_catalogo' nunca llega poblado
        # desde la app actual, asi que no sirve para distinguir creacion de edicion.
        nombre_area = data_couch.get('area_catalogo') or data_couch.get('incidente_area')

        if not ubicacion or not nombre_area:
            msg = 'Ubicacion Requerida' if not ubicacion else 'Nombre de Area Requerido'
            record['status'] = 'error'
            record['updated_at'] = self.today_str(date_format='datetime')
            record['last_error'] = msg
            self.cr_db.save(record)
            return {'status_code': 400, 'type': 'error', 'msg': msg, 'data': {}}

        # Una foto nueva llega como attachment del doc de couch, con file_path local y sin
        # file_url. do_attachments la sube y le pone el file_url en el mismo nodo; las que
        # no se pudieron subir se descartan para no guardar en LKF una ruta file:// del
        # telefono (update_area conserva entonces la foto que ya tenia el area).
        self.do_attachments(record)
        foto_area = [f for f in data_couch.get('area_foto', []) if self.is_valid_url(f.get('file_url', ''))]

        data = {
            'ubicacion': ubicacion,
            'area': nombre_area,
            'nombre_nueva_area': nombre_area,
            'tipo_de_area': data_couch.get('tipo_area', ''),
            'foto_area': foto_area,
            'qr_area': data_couch.get('area_tag_id', ''),
        }

        # La app manda {lat: 0, long: 0} cuando el telefono no tuvo ubicacion: se ignora
        # para no guardar un punto falso (el mapa oculta los 0,0).
        geo_area = self.parse_geolocation(record.get('geolocation'))
        if geo_area:
            self.geolocation_area = {'latitude': geo_area[0], 'longitude': geo_area[1]}

        # Edicion: el _id del doc de couch ya existe en Areas de las Ubicaciones (el area
        # se creo con force_id o la app reusa el _id del catalogo). Se actualiza por _id
        # porque buscar por nombre falla cuando el usuario renombro el area.
        # El nombre se compara sin importar mayusculas ni espacios de las orillas.
        if self.get_record_ubicacion(record_id=_id):
            otra_area = self.get_record_ubicacion(ubicacion=ubicacion, area=nombre_area, ignore_case=True)
            if otra_area and str(otra_area.get('_id')) != str(_id):
                res = {'status_code': 400, 'msg': f'Ya existe otra area "{otra_area.get("area")}" en {ubicacion}'}
            else:
                res = self.update_area(data, record_id=_id)
        # _id nuevo con un nombre que ya existe en la ubicacion: es un duplicado. Antes se
        # actualizaba el area existente, lo que sobrescribia el area de otro usuario (o
        # fallaba con "You don't have the form shared" si no podia editarla). La app,
        # para configurar un area existente, ya reusa el _id del catalogo y cae arriba.
        elif otra_area := self.get_record_ubicacion(ubicacion=ubicacion, area=nombre_area, ignore_case=True):
            res = {'status_code': 400, 'msg': f'Ya existe un area "{otra_area.get("area")}" en {ubicacion}'}
        else:
            # Area nueva: se fuerza que el _id en Mongo coincida con el _id de CouchDB.
            res = self.create_new_area(data, force_id=_id)

        if res.get('status_code') in (200, 201, 202, 208):
            record['status'] = 'received'
            record.pop('last_error', None)
            self.cr_db.save(record)
            res = {'status_code': 200, 'type': 'success', 'msg': 'Area synced', 'data': {}}
        else:
            record['status'] = 'error'
            last_error = res.get('json') or res.get('msg') or 'Error al sincronizar el area'
            if isinstance(last_error, dict):
                last_error = last_error.get('exception', last_error)

            res = {'status_code': 400, 'type': 'error', 'msg': last_error, 'data': {}}
            record['updated_at'] = self.today_str( date_format='datetime')
            record['last_error'] = last_error
            self.cr_db.save(record)
        return res

    def group_records_by_type(self, records):
        """
        Regresa un diccionario con los registros agrupados por type.
        Ej:
        {
            "rondin": [rec1, rec2],
            "check_area": [rec3],
            "area": [rec4, rec5],
            "unknown": [rec6]
        }
        """
        grouped = {}

        for rec in records:
            r_type = rec.get('type') or 'unknown'
            if r_type not in grouped:
                grouped[r_type] = []
            grouped[r_type].append(rec)

        return grouped

    def process_stage_in_parallel(self, records, handler, max_workers=10):
        """
        Procesa en paralelo los tipos de registros segun su tipo
        """
        stage_results = []

        if not records:
            return stage_results

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(handler, rec): rec
                for rec in records
            }

            for future in as_completed(futures):
                rec = futures[future]
                try:
                    result = future.result()
                    stage_results.append(result)

                    with self.results_lock:
                        self.results["result"].append(result)
                        if result.get("status_code") in [200, 201, 202, 208]:
                            self.results["success"] += 1
                        else:
                            self.results["failed"] += 1
                            self.results["errors"].append({
                                "id": rec.get('_id'),
                                "error": result.get("msg")
                            })

                except Exception as e:
                    with self.results_lock:
                        self.results["failed"] += 1
                        self.results["errors"].append({
                            "id": rec.get('_id'),
                            "error": str(e)
                        })

        return stage_results

    PENDING_MEDIA_MAX_HOURS = 72
    PENDING_MEDIA_MAX_RETRIES = 5

    def reabrir_checks_con_adjuntos_pendientes(self):
        """
        Reabre (status 'synced') los checks de area ya recibidos cuyo audio/foto no se pudo
        subir a Backblaze en su sync. La app replica primero el documento y despues el
        attachment binario: si el sync corre entre las dos cosas, do_attachments no encuentra
        el attachment, el nodo se queda con file_path sin file_url y el check se marca
        'received'. Cuando el attachment ya llego a CouchDB, el siguiente sync lo sube; sin
        esto nadie volvia a procesar el check.
        Solo reabre si el attachment ya esta en el documento, dentro de una ventana de
        PENDING_MEDIA_MAX_HOURS y hasta PENDING_MEDIA_MAX_RETRIES intentos.
        Return:
            reabiertos (list): _id de los checks reabiertos
        """
        desde = time_module.time() - self.PENDING_MEDIA_MAX_HOURS * 3600
        reabiertos = []
        docs = self.cr_db.find({
            "selector": {
                "type": "check_area",
                "status": "received",
                "status_user": "completed",
                "updated_at": {"$gt": desde},
            },
            "limit": 500
        })
        for doc in docs:
            if doc.get('media_retries', 0) >= self.PENDING_MEDIA_MAX_RETRIES:
                continue
            adjuntos = doc.get('_attachments') or {}
            pendientes = self.find_pending_media_nodes(doc.get('record'))
            if not any((p['node'].get('name') or p['node'].get('file_name')) in adjuntos for p in pendientes):
                continue
            doc['status'] = 'synced'
            doc['media_retries'] = doc.get('media_retries', 0) + 1
            self.cr_db.save(doc)
            reabiertos.append(doc.get('_id'))
        print(f"[sync_records] checks reabiertos por adjuntos pendientes: {len(reabiertos)}")
        return reabiertos

    def sync_records(self, app_records=[]):
        """
        Obtiene todos los registros de cocuhdb que esten con "status_user": "completed" y los
        procesa segun sea el tipo.
        """
        print("ACTUALIZACION DE ADDONSSSSSS")
        print("\n" + "="*60)
        print("[sync_records] INICIO")
        try:
            self.reabrir_checks_con_adjuntos_pendientes()
        except Exception as e:
            print(f"[sync_records] no se pudieron reabrir checks con adjuntos pendientes: {e}")
        record_list = []
        records = self.cr_db.find({
            "selector": {
                "status_user": "completed",
                "status": "synced",
            },
            "limit": 1000
        })
        record_list += list(records)
        #TODO DELETE una vez que ya se hayan migrado todas las apps
        # backward compatibility: checks viejos
        records_check = self.cr_db.find({
            "selector": {
                "$and": [
                    {
                        "status_check": "completed"
                    },
                    {
                        "$or": [
                            {"status": {"$exists": False}},
                            {"status": "synced"},
                        ]
                    }
                ]
            },
            "limit": 1000
        })
        record_list += list(records_check)

        #TODO DELETE una vez que ya se hayan migrado todas las apps
        # backward compatibility: checks viejos
        records_rondin = self.cr_db.find({
            "selector": {
                "$and": [
                    {
                        "status_check": "completed"
                    },
                    {
                        "$or": [
                            {"status": {"$exists": False}},
                            {"status": "synced"},
                        ]
                    }
                ]
            },
            "limit": 1000
        })
        record_list += list(records_rondin)
        # quitar duplicados
        unique_records = {}
        for rec in record_list:
            unique_records[rec.get('_id')] = rec
        # Reintento de la app: las areas en error no entran al query de arriba (solo
        # "synced"), asi que el boton Reintentar no hacia nada. Se agregan solo las que la
        # app pidio por _id, y solo areas: rondines y checks no se reintentan aqui porque
        # repetirlos puede duplicar bitacoras.
        for app_rec in app_records or []:
            _id = app_rec.get('_id') if isinstance(app_rec, dict) else None
            if not _id or _id in unique_records:
                continue
            rec = self.cr_db.get(_id)
            if rec and rec.get('type') == 'area' and rec.get('status') == 'error' \
                    and rec.get('status_user') == 'completed':
                print(f"[sync_records] Reintento de area en error: {_id}")
                unique_records[_id] = rec
        record_list = list(unique_records.values())
        print(f"[sync_records] Total registros a procesar (duplicados): {len(record_list)}")
        if not record_list:
            print("[sync_records] No hay registros pendientes de sync")
            return

        self.results = {
            "success": 0,
            "failed": 0,
            "errors": [],
            "result": []
        }
        self.results_lock = threading.Lock()

        grouped_records = self.group_records_by_type(record_list)
        print(f"[sync_records] Tipos agrupados: { {k: len(v) for k, v in grouped_records.items()} }")

        area_results = self.process_stage_in_parallel(
            grouped_records.get('area', []),
            self.process_area_record,
            max_workers=10
        )
        print(f"[sync_areas] Areas procesadas: {len(area_results)}")

        #todo
        if grouped_records.get('incidencia'):
            response = acceso_obj.sync_incidence_to_lkf(record=record)

        # 1. primero checks
        check_records = grouped_records.get('check_area', [])
        print(f"\n[sync_areas] --- STAGE 1: check_area ({len(check_records)} registros) ---")
        checks_by_rondin = self.process_check_area_stage(check_records, threading=True)
        print(f"[sync_records] checks_by_rondin keys: {list(checks_by_rondin.keys())}")
        for rid, cks in checks_by_rondin.items():
            ok = [c for c in cks if c.get('ok')]
            fail = [c for c in cks if not c.get('ok')]
            print(f"  rondin_id={rid}: {len(cks)} checks ({len(ok)} ok, {len(fail)} failed)")

        # 2. luego rondines explícitos
        rondin_records = grouped_records.get('rondin', [])
        print(f"\n[sync_records] --- STAGE 2: rondin ({len(rondin_records)} registros) ---")
        rondin_results = self.process_rondin_stage(rondin_records)
        print(f"[sync_records] rondin_results: {rondin_results}")

        # 3. rondines derivados de checks que NO tenían registro rondin explícito en Stage 2
        already_synced = {r.get('_id') for r in rondin_records}
        pending_checks_by_rondin = {rid: cks for rid, cks in checks_by_rondin.items() if rid not in already_synced}
        print(f"\n[sync_records] --- STAGE 3: update_rondines_from_checks ({len(pending_checks_by_rondin)} rondines pendientes, {len(checks_by_rondin) - len(pending_checks_by_rondin)} ya procesados en Stage 2) ---")
        missing_rondin_results = self.update_rondines_from_checks(pending_checks_by_rondin)
        print(f"[sync_records] missing_rondin_results: {missing_rondin_results}")

        print(f"\n[sync_records] FIN — success={self.results['success']} failed={self.results['failed']}")
        if self.results['errors']:
            print(f"[sync_records] Errores: {self.results['errors']}")
        print("="*60 + "\n")

        return {
            "results": self.results,
            "rondin_results": rondin_results,
            "missing_rondin_results": missing_rondin_results,
        }

    def process_area_record(self, rec):
        return self.config_area(rec)

    def process_checks(self, checks_details, rondin_id, rondin_name):
        #! Se crean los payloads para crear los checks en Linkaform
        payloads = []
        for i in checks_details:
            check_evidencias = i.get('record', {}).get('evidencia_incidencia', [])
            check_documentos = i.get('record', {}).get('documento_incidencia', [])
            check_incidencias = i.get('record', {}).get('incidencias', [])

            # Build a map of file_name -> file_url to check existing URLs
            existing_urls = {}
            for item in check_evidencias + check_documentos:
                existing_urls[item.get('file_name')] = item.get('file_url', '')
            for inc in check_incidencias:
                for item in inc.get('evidencia', []) + inc.get('documento', []):
                    existing_urls[item.get('file_name')] = item.get('file_url', '')

            attachments = i.get('_attachments', {})
            media = self.do_attachments(attachments)
            if attachments:
                for m in media:
                    m_name = m.get('file_name')
                    m_url = m.get('file_url')

                    for item in check_evidencias:
                        if item.get('file_name') == m_name:
                            item['file_url'] = m_url

                    for item in check_documentos:
                        if item.get('file_name') == m_name:
                            item['file_url'] = m_url

                    for incidencia in check_incidencias:
                        for item in incidencia.get('evidencia', []):
                            if item.get('file_name') == m_name:
                                item['file_url'] = m_url
                        for item in incidencia.get('documento', []):
                            if item.get('file_name') == m_name:
                                item['file_url'] = m_url

                i['updated_at'] = self.today_str( date_format='datetime')
                self.cr_db.save(i)

            record = i.get('record', {})
            payload = {k: record[k] for k in self.check_area_filter.keys() if k in record}
            payload.update({
                'record_id': i.get('_id'),
                'rondin_id': rondin_id,
                'rondin_name': rondin_name
            })
            payloads.append(payload)
        return payloads
