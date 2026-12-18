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

# Importaciones necesarias
import simplejson, importlib
import hashlib, re, os, time, zipfile, wget, random, shutil, datetime, unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from bson.objectid import ObjectId
from bson import errors
from datetime import timedelta
from couchdb.http import ResourceNotFound

from .model import BaseModel


month_dict = {
    'enero':1,
    'febrero':2,
    'marzo':3,
    'abril':4,
    'mayo':5,
    'junio':6,
    'julio':7,
    'agosto':8,
    'septiembre':9,
    'octubre':10,
    'noviembre':11,
    'diciembre':12,
}

class Base(BaseModel):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
       super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)

    def get_couch_user_db(self, db_name):
        """
        Retorna la instancia de la DB. Si no existe,
        crea la base de datos en CouchDB si no existe.
        """
        try:
            # Intentar acceder a la DB (si existe, regresa la instancia)
            db = self.lkf_api.couch.set_db(db_name)
        except ResourceNotFound:
            # La DB no existe, crearla
            try:
                user_id = db_name.split('_')[-1]
                db_type , user_id = db_name.split('_')
                response = self.lkf_api.create_user_couch_db(user_id, db_type)
                db = self.lkf_api.couch.set_db(db_name)
            except Exception as e:
                self.LKFException(f'Error al crear la base de datos {db_name}: Exception: {str(e)}')
        except Exception as e:
            self.LKFException(f'Error inesperado al acceder a la base de datos {db_name}: Exception: {str(e)}')

        return db

    def clean_db(self, status='received', batch_size=300):
        """
        Borra todos los registros con status 'received' en batches
        """
        total_deleted = 0

        while True:
            mango_query = {
                "selector": {
                    "status": status
                },
                "limit": batch_size,
                "fields": ["_id", "_rev"]
            }
            if status == 'all':
                mango_query = {
                    "selector": {
                        "_id": {"$gt":None}
                    },
                    "limit": batch_size,
                    "fields": ["_id", "_rev"]
                }
            result = self.cr_db.find(mango_query)

            docs = list(result)  # 🔥 FIX AQUÍ

            if not docs:
                print("No hay más registros para borrar")
                break

            to_delete = [
                {
                    "_id": doc["_id"],
                    "_rev": doc["_rev"],
                    "_deleted": True
                }
                for doc in docs
            ]

            response = self.cr_db.update(to_delete)

            total_deleted += len(to_delete)

            print(f"Batch eliminado: {len(to_delete)} | Total: {total_deleted}")

        return total_deleted

    def purge_deleted(self, batch_size=100):
        """
        Purga de CouchDB los tombstones (docs con _deleted) usando _changes + _purge.
        _purge no se replica a bases externas (dispositivos moviles).
        """
        total_purged = 0
        since = 0

        while True:
            changes = self.cr_db.changes(since=since, limit=1000)
            results = changes.get('results', [])
            if not results:
                break
            since = changes.get('last_seq', since)

            to_purge = {}
            for row in results:
                if row.get('deleted'):
                    to_purge[row['id']] = [row['changes'][0]['rev']]

            ids = list(to_purge.keys())
            for i in range(0, len(ids), batch_size):
                batch = {_id: to_purge[_id] for _id in ids[i:i + batch_size]}
                self.cr_db.resource('_purge').post_json(body=batch)
                total_purged += len(batch)
                print(f"Batch purgado: {len(batch)} | Total: {total_purged}")

            if len(results) < 1000:
                break

        return total_purged

    def clean_and_purge_db(self, status='received'):
        """
        Borra los registros con el status dado y purga los tombstones resultantes.
        """
        deleted = self.clean_db(status=status)
        purged = self.purge_deleted()
        return {
            'status_code': 200,
            'type': 'success',
            'msg': f'{deleted} registros eliminados, {purged} purgados',
            'data': {'deleted': deleted, 'purged': purged},
        }

    def get_epoch(self, value):
        # si ya es epoch (int o float), lo regresa igual
        if isinstance(value, (int, float)):
            return int(value)

        # si es string tipo datetime, lo convierte
        if isinstance(value, str):
            try:
                dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
                return int(dt.timestamp())
            except:
                return None

        return None

    def create_user_account(self, user_data):
        """
        Alta de usuarios con la forma Usuarios VIEJA (Contraseña Temporal, sin
        token ni enlace). La usa create_user.py en cuentas que no tienen la forma
        nueva ni Sanic (hergo). La forma nueva usa create_user_sdk.py en Sanic.
        """
        if user_data.get(self.f['new_user_status']) == 'creado':
            return self.LKFException({'title': 'Advertencia', 'msg': 'Este usuario ya está creado.'})

        complete_name = user_data.get(self.f['new_user_complete_name'])
        email = user_data.get(self.f['new_user_email'])
        username = user_data.get(self.f['new_user_username'])
        phone = user_data.get(self.f['new_user_phone'])
        password = user_data.get(self.f['new_user_temp_password'])
        position = user_data.get(self.f['new_user_position'], '')

        body_request = {
            "first_name": complete_name,
            "email": email,
            "username": username,
            "password": password,
            "password2": password,
            "position": position,
            "phone": phone,
            "permissions": [],
            "company": "",
            "send_welcome": False
        }

        created_epoch = int(time.time())
        response = self.lkf_api.create_user(body_request)
        if response.get('status_code') in [200, 201, 202]:
            # create_user no regresa el user_id: se busca con get_updated_users
            # desde justo antes del alta, filtrando por username (unico).
            # El script corre en runtime "before": se muta user_data (el mismo
            # dict que self.answers) para que salga como replace_ans.
            recent_users = self.lkf_api.get_updated_users(created_epoch)
            new_user_id = next((u.get('id') for u in recent_users if u.get('username') == username), None)
            if new_user_id:
                user_data[self.f['new_user_id']] = new_user_id
                user_data[self.f['new_user_status']] = 'creado'
            # La contraseña ya quedo en el usuario de LinkaForm: no se guarda en el
            # registro (sale en replace_ans y en el log del script).
            user_data.pop(self.f['new_user_temp_password'], None)
        return response

    def get_user_by_username(self, username):
        #TODO Checar por que el form id de Usuarios no trae el id correcto
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": 129150,
            f"answers.{self.f['new_user_username']}": username,
        }

        query_visitas = [
            {'$match': match_query},
            {'$limit': 1},
        ]

        resultado = self.format_cr(self.cr.aggregate(query_visitas))
        if resultado:
            return resultado[0]
        else:
            return self.LKFException({
                "status_code": 400,
                "msg": f"El username: {username} no se encuentra registrado."
            })

    def update_user_register(self, username, userId):
        actual_user = self.get_user_by_username(username=username)
        folio = actual_user.get('folio')
        answers = {
            self.f['new_user_id']: userId,
            self.f['new_user_status']: 'creado',
        }
        if answers:
            #TODO Checar por que el form id de Usuarios no trae el id correcto
            res = self.lkf_api.patch_multi_record(answers=answers, form_id=129150, folios=[folio])
            return res

    def share_menus_script(self, user_id):
        """
        Bootstrap de menus: comparte el script de menus (self.SCRIPT_MENUS) y el
        catalogo ELEMENTOS_MENU (self.MENUS_CATALOG_ID) con el usuario. Sin
        cualquiera de los dos el usuario no puede obtener sus menus, asi que no
        dependen del workflow de CONFIGURACION_MENUS. Solo agrega (no descomparte)
        y omite lo que el usuario ya tiene.
        No lanza excepcion: regresa {'ok': bool, 'errors': [...]} para no frenar
        a quien lo llama.
        """
        errors = []
        owner = f"/api/infosync/user/{user_id}/"
        # Mismas protecciones que set_item_permits: lectura confiable, un solo envio
        # y sin repetir lo mandado en los ultimos PERMISOS_ENVIOS_MIN minutos.
        recent = self._recent_sends(user_id)
        sent_keys = []
        pendientes = (
            ('script', self.SCRIPT_MENUS, f"/api/infosync/get_scripts/{self.SCRIPT_MENUS}/", self.lkf_api.share_script),
            ('catalog', self.MENUS_CATALOG_ID, f"/api/infosync/item/{self.MENUS_CATALOG_ID}/", self.lkf_api.share_form),
        )
        for item_type, item_id, uri, share in pendientes:
            if not self._valid_item_id(item_id) or f'share:{item_type}:{item_id}' in recent:
                continue
            user_items = self._read_user_items(user_id, item_type)
            if user_items is None:
                errors.append({item_type: item_id, 'error': 'no se pudieron leer los permisos del usuario'})
                continue
            if item_id in {i.get('id') for i in user_items}:
                continue
            res = share({"file_shared": uri, "owner": owner, "perm": "can_read_item"})
            status = res.get('status_code')
            if isinstance(status, int) and 200 <= status < 300:
                sent_keys.append(f'share:{item_type}:{item_id}')
            else:
                errors.append({item_type: item_id, 'status_code': status})
        self._save_sends(user_id, sent_keys)

        if errors:
            print('Error al compartir bootstrap de menus', user_id, errors)
        return {'ok': not errors, 'errors': errors}

    def _project_format(self, data):
        return self.project_format(data)

    def get_config(self, *args, **kwargs):
        if not self.GET_CONFIG:
            # print(dddd)
            match_query ={
                 'form_id': self.CONFIGURACIONES,
                 'deleted_at' : {'$exists':False},
            }
            if 'query' in kwargs:
                match_query.update(kwargs['query'])
            project_ids = self._project_format(self.config_fields)

            aggregate = [
                {'$match': match_query},
                {'$limit':kwargs.get('limit',1)},
                {'$project': project_ids },
                ]
            self.GET_CONFIG =  self.format_cr(self.cr.aggregate(aggregate) )
        result = {}
        for res in self.GET_CONFIG:
            args = args or list(self.config_fields.keys())
            result = {arg:res[arg] for arg in args if res.get(arg)}
        return result if result else None

    def load(self, module , module_class=None, import_as=None, **kwargs):
        if not module_class:
            module_class = module
        if not import_as:
            import_as = module_class
        self.master = False
        #if module not in kwargs.get('MODULES'):
        if hasattr(self, import_as):
            pass
        else:
            # from lkf_addons.addons.stock.app import Stock
            imp_module = importlib.import_module(f'lkf_addons.addons.{module.lower()}.app')
            AddonsClass = getattr(imp_module, module_class)
            # scripts = importlib.import_module('{}.items.scripts'.format(module))
            setattr(self, import_as, AddonsClass(self.settings, sys_argv=self.sys_argv, use_api=self.use_api, **self.kwargs))
            if module not in self.kwargs['MODULES']:
                self.kwargs['MODULES'].append(module)

    def match_update(self, match, **kwargs):
        """ Acutaliza el match de un query reemplaza llaves de busqueda por llaves dentro de kwargs"""
        match_keys = list(match.keys())
        for k in match_keys:
            if k in ('$or', '$and'):
                or_keys = match[k]
                for ids, o in enumerate(or_keys):
                    match[k][ids] = self.match_update(o, **kwargs)
            if k in kwargs:
                value = kwargs[k]
                if type(value) in (list, tuple):
                    match.update({k:{'$in':value}})
                else:
                    match.update({k:value})
        return match

    def get_visible_user_ids(self):
        """ Ids de los usuarios cuyos registros puede ver el usuario actual.
        Admin (can_manage_users) ve a todos los usuarios de la cuenta; supervisor
        de grupo ve a sus supervisados y a si mismo. Lista vacia = solo lo suyo."""
        user_id = self.user.get('user_id')
        user = self.lkf_api.get_user_by_id(user_id)
        if isinstance(user, dict) and 'can_manage_users' in (user.get('permissions') or []):
            return [u['id'] for u in self.lkf_api.get_all_users()]
        supervised = self.lkf_api.get_supervised_users()
        if not isinstance(supervised, list) or not supervised:
            return []
        user_ids = {s['user_id'] for s in supervised}
        user_ids.add(user_id)
        return list(user_ids)

    def send_email_by_form_answers(self, data):
        answers = {}
        if isinstance(data.get('email_to'), list):
            data['email_to'] = data.get('email_to', [])[0]
        answers.update({
            f"{self.envio_correo_fields['email_from']}":data['email_from'],
            f"{self.envio_correo_fields['titulo']}":data['titulo'],
            f"{self.envio_correo_fields['nombre']}":data['nombre'],
            f"{self.envio_correo_fields['email_to']}":data['email_to'],
            f"{self.envio_correo_fields['msj']}":data['mensaje'],
            f"{self.envio_correo_fields['enviado_desde']}":data.get('enviado_desde'),
            })
        return answers

    def send_email_by_form(self, data):
        metadata = self.lkf_api.get_metadata(form_id=self.ENVIO_DE_CORREOS)
        metadata.update({
            "properties": {
                "device_properties":{
                    "System": "Addons",
                    "Process": "Creación de envio de correo",
                    "Action": "send_email_by_form",
                }
            },
        })
        #---Define Answers
        answers = self.send_email_by_form_answers(data)
        metadata.update({'answers':answers})
        return self.lkf_api.post_forms_answers(metadata)

    def strip_special_characters(self, value, underscore = False, remove_spaces=True):
        res = ''
        try:
            res = str(value)
        except UnicodeEncodeError:
            try:
                res = str(value.decode('utf-8'))
            except AttributeError:
                res = str(value)
        except:
            res = value
        if underscore:
            res = res.replace(' ','_').lower()
        if type(res) == str:
            res = res.replace('\xa0', '')
            res = res.replace('\xc2','')
            res = res.replace('\t','')
            if remove_spaces:
                res = res.strip()
        return res

    def update_parent_record(self, answers):
        res = self.cr_wkf.find({'workflow_record_id':ObjectId(self.record_id)})
        response = []
        for x in res:
            response.append(self.lkf_api.patch_multi_record(
                answers = answers,
                form_id=self.PARENT_FORM_ID,
                record_id=[str(x.get('record_id'))]
            ))
            print('response',response)
        return response

    def update_status_record(self,  status, msg_comentarios='', record_ids=[], form_id=None ):
        """
        Acutaliza el status de un registro, ya se el registro propio o si se propirciona record_ids
        los registros de los record ids

        Params:
        OJO: La funcion se base a self.current_record['answers'], si se va  acutalizar otro registro,
        actualizar el current_record['asnwers'], con los valores deseados
        msg_comentarios: Id de comentarios
        record_ids:  Opcional, lista de registros a acutalizar
        form_id: Opcional, pero obligatoria si se envia reocrd_ids
        """
        self.current_record['answers'][self.f['field_id_status']] = status
        if msg_comentarios:
            self.current_record['answers'][self.f['field_id_comentarios']] = msg_comentarios
        if record_ids:
            if not form_id:
                self.LKFException('Necesitas proporcionar un Form Id para hacer la actualizacion')
            res = self.lkf_api.patch_multi_record(
                answers = self.current_record['answers'],
                form_id = form_id,
                record_id = record_ids)
        else:
            res = self.lkf_api.patch_record(self.current_record, self.record_id)
        return res

    def upload_docto(self, nueva_ruta, file_to_load, id_forma_seleccionada, id_field):
        file_link, file_name = os.path.split(file_to_load)
        rb_file = open(nueva_ruta+file_name,'rb')
        dir_file = {'File': rb_file}
        try:
            upload_data = {'form_id': id_forma_seleccionada, 'field_id':id_field}
            upload_url = self.lkf_api.post_upload_file(data=upload_data, up_file=dir_file)
            rb_file.close()
        except Exception as e:
            rb_file.close()
        try:
            file_url = upload_url['data']['file']
            update_file = {'file_name':file_to_load, 'file_url':file_url}
        except Exception as e:
            print('------- error al subir el docto:',e)
            update_file = {"error":"Fallo al subir el archivo"}
        return update_file

    def format_menus(self, data):
        """
        Formatea los datos de los registros obtenidos en el catalogo de ELEMENTOS MENU
        para obtener los menus.
        """
        if not data:
            return []
        if not isinstance(data, list) or not all(isinstance(i, dict) for i in data):
            # search_catalog devuelve un dict/str de error cuando no hay sesion valida.
            raise ValueError(
                "No se pudo leer el catalogo de menus (¿sesion expirada o sin JWT?): "
                f"{str(data)[:200]}"
            )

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
                "seccion_href":       item.get(f['catalog_seccion_href']),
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
                "item_icon":          item.get(f['catalog_item_icon']),
                "seccion_description": item.get(f['catalog_seccion_description']),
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
        data = self.format_menus(self.lkf_api.search_catalog( self.MENUS_CATALOG_ID, mango_query))
        return data

    def get_structured_mobile_menu(self, data):
        """
        Agrupa una lista plana de items de menú en la estructura
        jerárquica para móvil: módulo > submodulos > items.
        """
        modules_dict = {}

        for item in data:
            if str(item.get('plataforms') or '').lower() != 'mobile':
                continue

            menu_key    = item.get('menu_key') or self.slugify(item.get('menu', ''), '_')
            seccion_key = item.get('seccion_key') or self.slugify(item.get('seccion', ''), '_')

            if menu_key not in modules_dict:
                modules_dict[menu_key] = {
                    'id':         menu_key.replace('_', '-'),
                    'key':        menu_key,
                    'label':      item.get('menu', ''),
                    'icon':       item.get('menu_icon'),
                    'order':      item.get('menu_order') or len(modules_dict) + 1,
                    'submodules': {}
                }

            submodules = modules_dict[menu_key]['submodules']

            if seccion_key not in submodules:
                submodules[seccion_key] = {
                    'id':         seccion_key.replace('_', '-'),
                    'key':        seccion_key,
                    'label':      item.get('seccion', ''),
                    'description': item.get('seccion_description') or '',
                    'order':      item.get('seccion_order') or len(submodules) + 1,
                    'icon':       item.get('seccion_icon'),
                    'iconBgColor': item.get('seccion_icon_color'),
                    'items':      {}
                }

            item_key = item.get('key') or self.slugify(item.get('elemento', ''), '_')
            if item_key not in submodules[seccion_key]['items']:
                item_order = item.get('item_order')
                item_data = {
                    'key':   item_key,
                    'label': item.get('elemento', ''),
                    'type':  item.get('type', 'link'),
                    # 0 es un orden valido (ej. nuevo_rondin va antes que "Todos")
                    'order': item_order if item_order is not None else len(submodules[seccion_key]['items']) + 1,
                    'icon':  item.get('item_icon') or '',
                }
                item_route = item.get('route_mobile')
                if item_route:
                    item_data['route'] = item_route
                submodules[seccion_key]['items'][item_key] = item_data

        modules = []
        for module in modules_dict.values():
            submodules = sorted(module['submodules'].values(), key=lambda s: s['order'])
            for s in submodules:
                items = sorted(s['items'].values(), key=lambda i: i['order'])
                # Un item 'link' con route hace que el submodulo navegue directo:
                # la app espera el route en el submodulo. Los demas items se
                # quedan (ej. accesos directos del grid de Accesos).
                link = next((i for i in items if i.get('type') == 'link' and i.get('route')), None)
                if link:
                    s['route'] = link['route']
                    items = [i for i in items if i is not link]
                s['items'] = items
            module = {**module, 'submodules': submodules}
            # Modulo con un solo submodulo de navegacion directa (ej. Turnos):
            # la app navega desde la card del Home, sin bottom sheet.
            if len(submodules) == 1 and not submodules[0]['items'] and submodules[0].get('route'):
                module['route'] = submodules[0]['route']
                del module['submodules']
            modules.append(module)

        return {'menu': sorted(modules, key=lambda m: m['order'])}

    def get_structured_web_menu(self, data):
        """
        Agrupa una lista plana de items de menú en la estructura
        jerárquica módulo > sección > items.
        """
        modules_dict = {}

        for item in data:
            if str(item.get('plataforms') or '').lower() != 'web':
                continue

            menu_key    = item.get('menu_key') or self.slugify(item.get('menu', ''), '_')
            seccion_key = item.get('seccion_key') or self.slugify(item.get('seccion', ''), '_')

            if menu_key not in modules_dict:
                modules_dict[menu_key] = {
                    'id':       menu_key.replace('_', '-'),
                    'key':      menu_key,
                    'label':    item.get('menu', ''),
                    'icon':     item.get('menu_icon'),
                    'order':    item.get('menu_order') or len(modules_dict) + 1,
                    'columns':  item.get('menu_columns'),
                    'sections': {}
                }

            sections = modules_dict[menu_key]['sections']

            if seccion_key not in sections:
                seccion_href = item.get('seccion_href')
                seccion_data = {
                    'id':     seccion_key.replace('_', '-'),
                    'key':    seccion_key,
                    'label':  item.get('seccion', ''),
                    'order':  item.get('seccion_order') or len(sections) + 1,
                    'column': item.get('seccion_column') or len(sections) + 1,
                    'items':  {}
                }
                if seccion_href:
                    seccion_data['href'] = seccion_href
                sections[seccion_key] = seccion_data

            item_href = item.get('href_web')
            item_key = item.get('key') or self.slugify(item.get('elemento', ''), '_')
            if item_key not in sections[seccion_key]['items']:
                item_data = {
                    'key':   item_key,
                    'label': item.get('elemento', ''),
                    'type':  item.get('type', 'link'),
                    'order': item.get('item_order') or len(sections[seccion_key]['items']) + 1,
                }
                if item_href:
                    item_data['href'] = item_href
                sections[seccion_key]['items'][item_key] = item_data

        modules = []
        for module in modules_dict.values():
            sections = sorted(module['sections'].values(), key=lambda s: s['order'])
            for s in sections:
                s['items'] = sorted(s['items'].values(), key=lambda i: i['order'])
            modules.append({**module, 'sections': sections})

        return {'modules': sorted(modules, key=lambda m: m['order'])}

    def get_user_menus(self, platform=''):
        print('esta entrando aqui...')
        """
        Obtiene los menus personalizados para el usuario
        actual desde los registros de la forma de CONFIGURACION MENUS.
        """
        query = [
            {"$match": {
                "form_id": self.MENUS_FORM,
                "deleted_at": {"$exists": False},
                f"answers.{self.USUARIOS_OBJ_ID}.{self.menu_form_fields['usuario_id']}": self.user.get('user_id')
            }},
            {"$sort": {"_id": -1}},
            {"$limit": 1},
            {"$project": {
                "_id": 0,
                "elementos": f"$answers.{self.menu_form_fields['elementos']}"
            }},
            {"$unwind": "$elementos"},
            {"$project": {
                "menu_key": f"$elementos.{self.MENUS_CATALOG_OBJ_ID}.{self.menu_form_fields['key']}",
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query), ids_label_dct=self.menu_form_fields)
        if data:
            menu_keys = [self.unlist(item['menu_key']) for item in data if item.get('menu_key')]
            data = self.get_format_user_menus(filter_keys=menu_keys)
        else:
            data = self.get_format_user_menus()

        if platform == 'mobile':
            return self.get_structured_mobile_menu(data)

        modules = self.get_structured_web_menu(data)
        return modules

    def set_comment_metadata(self, data):
        return {
            'created_by_username': self.user['username'],
            'created_by_id': self.user['user_id'],
            'created_by_name': self.user.get('name'),
            'created_at': time.time(),
            'data': data
        }

    def set_media_metadata(self, data):
        return {
            'created_by_username': self.user['username'],
            'created_by_id': self.user['user_id'],
            'created_by_name': self.user.get('name'),
            'created_at': time.time(),
            'data': data
        }

    def get_valid_object_id(self, value):
        """
        Regresa siempre un ObjectId valido a partir de `value`.
        - ObjectId o string de 24 hex: se respeta tal cual.
        - String hex mas largo (ej. uuid de 32, con o sin guiones): se recorta a 24.
        - Cualquier otra cosa (hex corto, texto): se deriva de forma determinista
          con md5, asi el mismo valor siempre da el mismo ObjectId.
        - Vacio o None: ObjectId nuevo.
        """
        if isinstance(value, ObjectId):
            return value
        if value is None or str(value).strip() == '':
            return ObjectId()
        raw = str(value).strip()
        if ObjectId.is_valid(raw):
            return ObjectId(raw)
        clean = raw.replace('-', '')
        if len(clean) > 24 and re.fullmatch(r'[0-9a-fA-F]+', clean):
            return ObjectId(clean[:24])
        return ObjectId(hashlib.md5(raw.encode('utf-8')).hexdigest()[:24])

    @staticmethod
    def _valid_item_id(value):
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _clave10_item_ids(self, item_type):
        """
        Ids de formas/catálogos/scripts de Clave10 (todos los menús de module_permits).
        Solo estos se pueden descompartir.
        """
        key = {'form': 'forms', 'catalog': 'catalogs', 'script': 'scripts'}[item_type]
        ids = set()
        configs = list(self.module_permits.values()) + list(getattr(self, 'key_permits', {}).values())
        for config in configs:
            ids.update(x for x in config.get(key, []) if self._valid_item_id(x))
        return ids

    def _can_unshare(self, item, item_type, item_needed):
        """
        True solo si el item se le compartió directo al usuario, es de Clave10 y sus menús
        ya no lo piden. Lo que llega por conexión, por grupo o es propio del usuario no se
        toca: descompartirlo se lo quita a todos los que lo reciben por ahí.
        """
        item_id = item.get('id')
        if not self._valid_item_id(item_id) or item_id in item_needed:
            return False
        if item_id not in self._clave10_item_ids(item_type):
            return False
        if not self._valid_item_id(item.get('shared_id')):
            return False
        if item.get('is_shared_from_connection') or item.get('group_id'):
            return False
        if item.get(f'is_my_{item_type}'):
            return False
        # Los catalogos que antes iban en 'always' no se descomparten en esta fase:
        # a los usuarios existentes se les dejan, solo dejan de darse a los nuevos.
        if item_type == 'catalog' and item_id in getattr(self, 'catalogos_sin_descompartir', set()):
            return False
        return True

    # Ultimos envios de permisos por usuario, para que dos guardados seguidos no repitan
    # los mismos shares/unshares mientras LinkaForm todavia no los refleja.
    PERMISOS_ENVIOS_COLL = 'clave10_permisos_envios'
    PERMISOS_ENVIOS_MIN = 15

    def _recent_sends(self, user_id):
        """Llaves enviadas al usuario en los ultimos PERMISOS_ENVIOS_MIN minutos."""
        try:
            doc = self.cr.database[self.PERMISOS_ENVIOS_COLL].find_one({'_id': int(user_id)}) or {}
        except Exception as e:
            print(f'No se pudo leer {self.PERMISOS_ENVIOS_COLL}: {e}')
            return set()
        limite = time.time() - self.PERMISOS_ENVIOS_MIN * 60
        return {k for k, ts in (doc.get('envios') or {}).items() if isinstance(ts, (int, float)) and ts >= limite}

    def _save_sends(self, user_id, keys):
        """Si Mongo falla no se frena el share: solo se pierde la proteccion."""
        if not keys:
            return
        now = time.time()
        try:
            self.cr.database[self.PERMISOS_ENVIOS_COLL].update_one(
                {'_id': int(user_id)},
                {'$set': {**{f'envios.{k}': now for k in keys}, 'updated_at': now}},
                upsert=True,
            )
        except Exception as e:
            print(f'No se pudo guardar {self.PERMISOS_ENVIOS_COLL}: {e}')

    def _read_user_items(self, user_id, item_type):
        """
        Items compartidos al usuario, o None si la lectura no es confiable (status no 2xx
        o respuesta que no es lista). Con None no se comparte ni descomparte nada: leer []
        por error lo recompartiria todo. Con 0 items LinkaForm responde 200 con
        {'meta': {'total_count': 0}, 'objects': []} en vez de []: eso si es lista vacia.
        """
        if item_type == 'form':
            res = self.lkf_api.get_user_forms(user_id)
        elif item_type == 'catalog':
            res = self.lkf_api.get_user_catalog(user_id)
        elif item_type == 'script':
            res = self.lkf_api.get_user_scripts(user_id, flat=True)
        else:
            self.LKFException(f'Item type not found: {item_type}')
        status = res.get('status_code')
        data = res.get('data')
        if isinstance(data, dict) and isinstance(data.get('objects'), list):
            data = data['objects']
        if not isinstance(status, int) or not 200 <= status < 300 or not isinstance(data, list):
            return None
        return [item for item in data if isinstance(item, dict)]

    def _unshare_user_items(self, user_id, item_type, items):
        """Manda un solo PATCH con los unshares, ya validados contra Clave10."""
        allowed_ids = self._clave10_item_ids(item_type)
        unshare_items_data = [{
            'uri': f"/api/infosync/file_shared/{item['shared_id']}/",
            'item_id': item['id'],
        } for item in items]
        # Ultima revision antes de mandar: un unshare con id vacio o ajeno a Clave10
        # puede quitarle el item a toda la cuenta. Si algo no cuadra no se manda nada.
        for data in unshare_items_data:
            shared_id = data['uri'].rstrip('/').rsplit('/', 1)[-1]
            if not shared_id.isdigit() or int(shared_id) <= 0 or data['item_id'] not in allowed_ids:
                self.LKFException(f'Unshare invalido para el usuario {user_id}: {data}')
        if unshare_items_data:
            return self.lkf_api.share_form(unshare_items_data, unshare=True)
        return {}

    def set_item_permits(self, user_id, item_needed, item_type):
        """
        Comparte los items necesarios para el usuario.
        Regresa la lista de items que no se pudieron compartir; un share fallido
        no corta los demas.

        Un solo envio por item, sin reintentos ni confirmacion inmediata: un share
        puede tardar minutos en verse en get_user_*, y reintentar por "aun no aparece"
        solo multiplica llamadas y duplicados. Solo un status no 2xx cuenta como falla.
        """
        share_data = {
            "owner": f"/api/infosync/user/{user_id}/",
            "perm": 'can_read_item',
        }
        failed = []
        user_item = self._read_user_items(user_id, item_type)
        if user_item is None:
            return [{'type': item_type, 'id': None, 'error': 'no se pudieron leer los permisos del usuario'}]

        recent = self._recent_sends(user_id)
        sent_keys = []
        unshare_items = [
            item for item in user_item
            if self._can_unshare(item, item_type, item_needed) and f"unshare:{item['shared_id']}" not in recent
        ]
        if unshare_items:
            res = self._unshare_user_items(user_id, item_type, unshare_items)
            if isinstance(res.get('status_code'), int) and 200 <= res['status_code'] < 300:
                sent_keys += [f"unshare:{item['shared_id']}" for item in unshare_items]
            # get_user_* muestra un solo share por item: si habia uno duplicado, aparece
            # hasta quitar el primero. Se vuelve a leer una vez y se quitan los que queden
            # con otro shared_id directo. Sin bucles.
            sent = {item['shared_id'] for item in unshare_items}
            unshared_ids = {item['id'] for item in unshare_items}
            again = self._read_user_items(user_id, item_type) or []
            duplicates = [
                item for item in again
                if item.get('id') in unshared_ids and item.get('shared_id') not in sent
                and self._can_unshare(item, item_type, item_needed)
            ]
            if duplicates:
                res = self._unshare_user_items(user_id, item_type, duplicates)
                if isinstance(res.get('status_code'), int) and 200 <= res['status_code'] < 300:
                    sent_keys += [f"unshare:{item['shared_id']}" for item in duplicates]

        user_item_ids = {item['id'] for item in user_item}
        items_to_share = {
            item_id for item_id in item_needed - user_item_ids
            if f'share:{item_type}:{item_id}' not in recent
        }
        for item_id in items_to_share:
            share_data["file_shared"] = f"/api/infosync/item/{item_id}/"
            res = self.lkf_api.share_form(share_data)
            status = res.get('status_code')
            if not isinstance(status, int) or not 200 <= status < 300:
                failed.append({'type': item_type, 'id': item_id, 'status_code': status})
            else:
                sent_keys.append(f'share:{item_type}:{item_id}')
        self._save_sends(user_id, sent_keys)
        return failed

    def set_user_permissions(self):
        """
        Comparte las Formas, Catalogos y Scripts necesarios para el usuario tomando en cuenta
        sus menus asignados.
        """
        data = self._labels(self.answers, ids_label_dct=self.menu_form_fields)
        user_id = data.get('usuario_id')
        if user_id and isinstance(user_id, list):
            user_id = user_id[0]
        # Si el usuario tiene varios registros, solo manda el más nuevo (el que leen el
        # front y la app). Guardar uno viejo no comparte ni descomparte nada.
        latest = self._latest_menu_record_id(user_id)
        if self.record_id and latest and str(latest) != str(self.record_id):
            msg = (f'Registro {self.record_id} no es el más nuevo del usuario {user_id} '
                   f'({latest}); no se cambian permisos.')
            print(msg)
            return {'skipped': True, 'msg': msg}
        return self.apply_user_menu_permissions(user_id, data.get('elementos', []))

    def _latest_menu_record_id(self, user_id):
        """_id del registro más nuevo de CONFIGURACION_MENUS del usuario, o None."""
        if not user_id:
            return None
        user_field = f"answers.{self.USUARIOS_OBJ_ID}.{self.menu_form_fields['usuario_id']}"
        match = {"form_id": self.MENUS_FORM, "deleted_at": {"$exists": False}, user_field: int(user_id)}
        record = next(iter(self.cr.find(match, {"_id": 1}).sort("_id", -1).limit(1)), None)
        return record['_id'] if record else None

    def apply_user_menu_permissions(self, user_id, elementos):
        """
        Igual que set_user_permissions, pero recibe user_id/elementos ya resueltos en vez de
        leerlos de self.answers -- permite correrla para varios usuarios en paralelo
        (ThreadPoolExecutor) sin que un hilo pise el self.answers de otro.
        """
        needed = self._menu_permits_needed(elementos)
        forms_needed, catalogs_needed, scripts_needed = needed['form'], needed['catalog'], needed['script']
        failed = []
        failed += self.set_item_permits(user_id, forms_needed, item_type='form')
        failed += self.set_item_permits(user_id, catalogs_needed, item_type='catalog')
        failed += self.set_item_permits(user_id, scripts_needed,  item_type='script')
        if failed:
            self.LKFException(f'Error al compartir permisos al usuario {user_id}: {failed}')

        return True

    @staticmethod
    def _menu_key(menu):
        """Nombre de menu como llave de module_permits: 'Incidencias / Fallas' -> 'incidencias_/_fallas'."""
        return (menu or '').lower().replace(' ', '_')

    def _mobile_menus(self, elementos):
        """Menus que el usuario tiene en la app (plataforma Mobile o both, sin importar mayusculas)."""
        menus = set()
        for i in elementos or []:
            plataformas = i.get('plataforms') or []
            if isinstance(plataformas, str):
                plataformas = [plataformas]
            if any(str(p).strip().lower() in ('mobile', 'both') for p in plataformas):
                menus.add(self._menu_key(i.get('menu')))
        menus.discard('')
        return menus

    def _menu_permits_needed(self, elementos):
        """
        Formas/catálogos/scripts que requieren los menús asignados (module_permits de
        base_utils), por tipo: {'form': set, 'catalog': set, 'script': set}.
        """
        needed = {'form': set(), 'catalog': set(), 'script': set()}
        menus = ['always'] + list({self._menu_key(i.get('menu')) for i in elementos or []})
        configs = [self.module_permits.get(menu, {}) for menu in menus]
        # Permisos por key (key_permits de base_utils): solo los de las keys asignadas.
        key_permits = getattr(self, 'key_permits', {})
        keys = {self.unlist(i.get('key')) for i in elementos or [] if i.get('key')}
        configs += [key_permits[k] for k in keys if k in key_permits]
        for config in configs:
            needed['form'].update(x for x in config.get('forms', []) if x)
            needed['catalog'].update(x for x in config.get('catalogs', []) if x)
            needed['script'].update(x for x in config.get('scripts', []) if x)
        return needed

    def _menu_config_records(self, user_ids=None):
        """Último registro de CONFIGURACION_MENUS por usuario (sin la cuenta padre)."""
        match = {"form_id": self.MENUS_FORM, "deleted_at": {"$exists": False}}
        user_field = f"answers.{self.USUARIOS_OBJ_ID}.{self.menu_form_fields['usuario_id']}"
        if user_ids:
            match[user_field] = {"$in": [int(u) for u in user_ids]}
        records = self.cr.find(match, {"answers": 1}).sort("_id", -1)
        by_user = {}
        for record in records:
            usuario = record['answers'].get(self.USUARIOS_OBJ_ID) or {}
            user_id = self.unlist(usuario.get(self.menu_form_fields['usuario_id']))
            if not user_id or str(user_id) == str(self.account_id) or user_id in by_user:
                continue
            data = self._labels(record['answers'], ids_label_dct=self.menu_form_fields)
            by_user[user_id] = {
                'user_id': user_id,
                'username': self.unlist(usuario.get(self.menu_form_fields['username'])) or '',
                'elementos': data.get('elementos', []),
            }
        return list(by_user.values())

    def _menu_permission_status(self, user):
        """
        Compara lo que piden los menús del usuario con lo que tiene compartido hoy en
        LinkaForm: {..user, 'faltan', 'sobran'} por tipo, o {'borrado': True} si el
        usuario ya no existe (404).
        """
        getters = {
            'form': self.lkf_api.get_user_forms,
            'catalog': self.lkf_api.get_user_catalog,
            'script': lambda user_id: self.lkf_api.get_user_scripts(user_id, flat=True),
        }
        nombres = {
            item_type: {str(info.get('id')): name for name, info in (self.lkm.module_data.get(item_type) or {}).items()}
            for item_type in getters
        }
        needed = self._menu_permits_needed(user['elementos'])
        faltan, sobran = {}, {}
        for item_type, getter in getters.items():
            res = getter(user['user_id'])
            if res.get('status_code') == 404:
                return {**user, 'borrado': True}
            items = [item for item in (res.get('data') or []) if isinstance(item, dict)]
            shared = {item['id']: item.get('name') for item in items}
            missing = sorted(needed[item_type] - set(shared))
            if missing:
                faltan[item_type] = [{'id': i, 'nombre': nombres[item_type].get(str(i), str(i))} for i in missing]
            # Reaplicar también descomparte esto (igual que el workflow de menús).
            extra = sorted(item['id'] for item in items if self._can_unshare(item, item_type, needed[item_type]))
            if extra:
                sobran[item_type] = [{'id': i, 'nombre': shared[i] or str(i)} for i in extra]
        return {**user, 'faltan': faltan, 'sobran': sobran}

    def get_menu_permission_gaps(self):
        """
        Usuarios con configuración de menús a los que les falta algún permiso compartido
        de los que piden sus menús. Los usuarios borrados en LinkaForm (404) solo se
        cuentan aparte: no hay nada que compartirles.
        """
        con_faltantes, borrados, errores = [], 0, []
        users = self._menu_config_records()
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {executor.submit(self._menu_permission_status, u): u for u in users}
            for future in as_completed(futures):
                user = futures[future]
                try:
                    r = future.result()
                except Exception as e:
                    errores.append({'user_id': user['user_id'], 'error': str(e)[:200]})
                    continue
                if r.get('borrado'):
                    borrados += 1
                elif r['faltan']:
                    r.pop('elementos', None)
                    r['total'] = sum(len(v) for v in r['faltan'].values())
                    r['total_sobran'] = sum(len(v) for v in r['sobran'].values())
                    con_faltantes.append(r)
        con_faltantes.sort(key=lambda u: -u['total'])
        return {'usuarios': con_faltantes, 'revisados': len(users), 'borrados': borrados, 'errores': errores}

    def reapply_menu_permissions(self, user_ids):
        """
        Vuelve a compartir los permisos de sus menús a los usuarios indicados, directo
        (sin pasar por el workflow) y sin tocar su registro de CONFIGURACION_MENUS.
        No confirma en el momento: un share puede tardar minutos en verse, y leerlo
        enseguida lo marcaria como falla. ok = LinkaForm acepto los envios (2xx); para
        revisar si ya se reflejo esta el Diagnostico.
        """
        resultados = []

        def aplicar(user):
            self.apply_user_menu_permissions(user['user_id'], user['elementos'])
            return {'user_id': user['user_id'], 'ok': True, 'error': None,
                    'msg': 'Enviado; puede tardar unos minutos en reflejarse.'}

        users = self._menu_config_records(user_ids)
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(aplicar, u): u for u in users}
            for future in as_completed(futures):
                user = futures[future]
                try:
                    resultados.append(future.result())
                except Exception as e:
                    resultados.append({'user_id': user['user_id'], 'ok': False, 'error': str(e)[:300]})
        encontrados = {r['user_id'] for r in resultados}
        for uid in user_ids or []:
            if int(uid) not in encontrados:
                resultados.append({'user_id': int(uid), 'ok': False, 'error': 'Sin configuración de menús'})
        return resultados

    # ------------------------------------------------------------------------------
    # Compartir masivo (1509). Solo por llamada directa (consola o Menús admin), nunca
    # por workflow, y solo comparte: el unshare sigue siendo por usuario al guardar su
    # registro. Un trabajo en Mongo guarda el plan y el avance:
    #   plan_mass_share   -> lee lo que le falta a cada usuario (por tandas, solo lectura)
    #   run_mass_share    -> un item por llamada: un PATCH con sus usuarios (topado por
    #                        tiempo), con intervalo entre llamadas y confirmar=True si son
    #                        muchos usuarios
    #   verify_mass_share -> despues de MASIVO_VERIFICAR_MIN, una lectura por item
    #   resend_mass_share -> regresa a pendientes lo que siga faltando (manual)
    # La respuesta del PATCH en lote es {} sin estado por usuario: un 2xx solo cuenta
    # como "enviado", lo que vale es la verificacion.
    # ------------------------------------------------------------------------------
    PERMISOS_TRABAJOS_COLL = 'clave10_permisos_trabajos'
    MASIVO_INTERVALO = 60        # segundos minimos entre un item y el siguiente
    MASIVO_AVISO_USUARIOS = 50   # un item para mas usuarios pide confirmar=True
    MASIVO_LOCK_SEG = 900        # cubre un PATCH grande (LinkaForm tarda ~2-3 s por usuario)
    MASIVO_LECTURAS_PARALELO = 3
    MASIVO_VERIFICAR_MIN = 10    # un share puede tardar minutos en verse
    MASIVO_PLAN_HORAS = 24       # un plan mas viejo ya no se corre
    MASIVO_SEG_POR_PAR = 2.5     # para el estimado
    # Tope por tiempo de cada PATCH: el proxy corta a los ~300 s con 502 y LinkaForm deja
    # el share a medias (procesa usuario por usuario). Lo caro es meter a cada usuario al
    # _security de CouchDB: un catalogo es 1 base, una forma es 1 base por cada catalogo
    # que usa. Medido en hergo (11-06): script ~0.1 s/usuario, catalogo ~1.6, forma con
    # 1 catalogo ~1.7 y con 4 ~5.9.
    MASIVO_LLAMADA_MAX_SEG = 200
    MASIVO_SEG_USUARIO = {'script': 0.2, 'catalog': 1.8}
    MASIVO_SEG_USUARIO_FORMA = (0.3, 1.5)   # base + por cada catalogo de la forma
    MASIVO_CATALOGOS_DESCONOCIDO = 10       # si no se pudo leer la forma, asumir pesada

    def _mass_jobs(self):
        return self.cr.database[self.PERMISOS_TRABAJOS_COLL]

    def _mass_job(self, job_id):
        try:
            return self._mass_jobs().find_one({'_id': ObjectId(job_id)})
        except Exception:
            return None

    def _mass_lock(self, job_id, seconds):
        """Toma el trabajo para una sola corrida a la vez (dos clics no mandan doble)."""
        now = time.time()
        return self._mass_jobs().find_one_and_update(
            {'_id': ObjectId(job_id), 'lock_hasta': {'$lt': now}},
            {'$set': {'lock_hasta': now + seconds}},
            return_document=True,
        )

    def _mass_save(self, job, unlock=False, estado=False):
        """Guarda el avance. El estado solo se escribe con estado=True, para no pisar un
        'pausado' que llegue mientras hay un PATCH en curso."""
        fields = {k: job[k] for k in ('por_revisar', 'revisados', 'sin_lectura', 'items',
                                       'plan_listo_at', 'ultimo_envio_at', 'log') if k in job}
        if estado:
            if job.get('estado') != 'pausado' and self._mass_estado_db(job['_id']) == 'pausado':
                job['estado'] = 'pausado'
            fields['estado'] = job['estado']
        fields['updated_at'] = time.time()
        if unlock:
            fields['lock_hasta'] = 0
        self._mass_jobs().update_one({'_id': job['_id']}, {'$set': fields})

    def _mass_estado_db(self, job_id):
        doc = self._mass_jobs().find_one({'_id': ObjectId(job_id)}, {'estado': 1}) or {}
        return doc.get('estado')

    @staticmethod
    def _ok_status(status):
        return isinstance(status, int) and 200 <= status < 300

    def _item_nombres(self):
        return {
            item_type: {str(info.get('id')): name for name, info in (self.lkm.module_data.get(item_type) or {}).items()}
            for item_type in ('form', 'catalog', 'script')
        }

    def _mass_summary(self, job, detalle=False, msg=None):
        items = list((job.get('items') or {}).values())
        envios = [e for i in items for e in i.get('enviados') or []]
        segundos = [e['segundos'] for e in envios if isinstance(e.get('segundos'), (int, float))]
        pendientes = sum(len(i.get('pendientes') or []) for i in items)
        res = {
            'job_id': str(job['_id']),
            'estado': job.get('estado'),
            'usuarios': len(job.get('usuarios') or []),
            'revisados': job.get('revisados', 0),
            'por_revisar': len(job.get('por_revisar') or []),
            'sin_lectura': job.get('sin_lectura') or [],
            'items': len(items),
            'pendientes': pendientes,
            'enviados': sum(len(e['uids']) for e in envios),
            'saltados': sum(len(i.get('saltados') or []) for i in items),
            'llamadas': len(envios),
            'llamadas_fallidas': sum(1 for e in envios if not self._ok_status(e.get('status'))),
            'seg_por_llamada': round(sum(segundos) / len(segundos), 1) if segundos else None,
            'ok': sum(len(i.get('ok') or []) for i in items),
            'faltan': sum(len(i.get('faltan') or []) for i in items),
            'estimado_min': round(pendientes * self.MASIVO_SEG_POR_PAR / 60, 1),
            'items_pendientes': sum(1 for i in items if i.get('pendientes')),
            'items_grandes': sorted(f"{i['type']}:{i['id']}" for i in items
                                    if len(i.get('pendientes') or []) > self.MASIVO_AVISO_USUARIOS),
        }
        # Estimado por item con el costo real (tipo y catalogos de la forma), solo si ya se
        # conoce: aqui no se hacen llamadas a LinkaForm.
        estimados = {f"{i['type']}:{i['id']}": self._mass_estimado(i) for i in items}
        if all(e is not None for e in estimados.values()):
            seg = sum(e['seg'] for e in estimados.values())
            llamadas = sum(e['llamadas'] for e in estimados.values())
            res['estimado_min'] = round(seg / 60, 1)
            res['llamadas_estimadas'] = llamadas
        res['ultimo_envio_at'] = job.get('ultimo_envio_at')
        res['created_at'] = job.get('created_at')
        if msg:
            res['msg'] = msg
        if detalle:
            res['detalle'] = sorted([{
                'item': f"{i['type']}:{i['id']}", 'tipo': i['type'], 'nombre': i.get('nombre'),
                'pendientes': len(i.get('pendientes') or []),
                'grande': len(i.get('pendientes') or []) > self.MASIVO_AVISO_USUARIOS,
                'enviados': sum(len(e['uids']) for e in i.get('enviados') or []),
                'llamadas': len(i.get('enviados') or []),
                'llamadas_fallidas': sum(1 for e in i.get('enviados') or [] if not self._ok_status(e.get('status'))),
                'segundos': round(sum(e.get('segundos') or 0 for e in i.get('enviados') or []), 1),
                'saltados': len(i.get('saltados') or []),
                'ok': len(i.get('ok') or []), 'faltan': i.get('faltan') or [],
                'catalogos': i.get('catalogos'),
                'llamadas_estimadas': (estimados[f"{i['type']}:{i['id']}"] or {}).get('llamadas'),
                'seg_estimados': (estimados[f"{i['type']}:{i['id']}"] or {}).get('seg'),
            } for i in items], key=lambda x: self._mass_orden(x['item'], job['items']))
        return res

    def _mass_estimado(self, item):
        """Llamadas y segundos que faltan para un item; None si es forma sin catalogos leidos."""
        n = len(item.get('pendientes') or [])
        if not n:
            return {'llamadas': 0, 'seg': 0}
        if item['type'] == 'form' and 'catalogos' not in item:
            return None
        seg = self._mass_seg_por_usuario(item)
        tope = max(1, int(self.MASIVO_LLAMADA_MAX_SEG // seg))
        return {'llamadas': -(-n // tope), 'seg': round(n * seg)}

    def _mass_orden(self, key, items):
        """Orden de envio: scripts (baratos), catalogos, y al final las formas, de la que
        usa menos catalogos a la que usa mas."""
        item = items.get(key) or {}
        rango = {'script': 0, 'catalog': 1, 'form': 2}.get(item.get('type'), 3)
        return (rango, item.get('catalogos') or 0, key)

    def list_mass_share(self, limit=5):
        """Los ultimos trabajos de la cuenta, para que el front retome uno sin terminar."""
        jobs = self._mass_jobs().find({}).sort('created_at', -1).limit(int(limit))
        return [self._mass_summary(job) for job in jobs]

    def plan_mass_share(self, job_id=None, user_ids=None, max_seconds=90):
        """
        Arma (o sigue armando) el plan: que items le faltan a cada usuario segun sus
        menus. Solo lectura de LinkaForm, por tandas de max_seconds. Sin job_id crea un
        trabajo nuevo con user_ids o con toda la cuenta.
        """
        if not job_id:
            users = [u['user_id'] for u in self._menu_config_records(user_ids)]
            now = time.time()
            job_id = self._mass_jobs().insert_one({
                'created_at': now, 'updated_at': now, 'estado': 'planeando', 'lock_hasta': 0,
                'usuarios': users, 'por_revisar': users, 'revisados': 0, 'sin_lectura': [],
                'items': {}, 'log': [],
            }).inserted_id
        job = self._mass_lock(job_id, max_seconds + 120)
        if not job:
            return {'error': 'El trabajo no existe o otra corrida lo esta usando.', 'job_id': str(job_id)}
        if job['estado'] != 'planeando':
            self._mass_save(job, unlock=True)
            return self._mass_summary(job, msg='El plan ya estaba listo.')
        try:
            nombres = self._item_nombres()
            t0 = time.time()
            while job['por_revisar'] and time.time() - t0 < max_seconds:
                lote = job['por_revisar'][:self.MASIVO_LECTURAS_PARALELO]
                records = {u['user_id']: u for u in self._menu_config_records(lote)}

                def revisar(uid):
                    rec = records.get(uid)
                    if not rec:
                        return uid, None
                    needed = self._menu_permits_needed(rec['elementos'])
                    faltan = {}
                    for item_type in ('form', 'catalog', 'script'):
                        tiene = self._read_user_items(uid, item_type)
                        if tiene is None:
                            return uid, None
                        faltan[item_type] = needed[item_type] - {i.get('id') for i in tiene}
                    return uid, faltan

                with ThreadPoolExecutor(max_workers=self.MASIVO_LECTURAS_PARALELO) as executor:
                    resultados = list(executor.map(revisar, lote))
                for uid, faltan in resultados:
                    if faltan is None:
                        job['sin_lectura'].append(uid)
                        continue
                    for item_type, ids in faltan.items():
                        for item_id in ids:
                            item = job['items'].setdefault(f'{item_type}:{item_id}', {
                                'type': item_type, 'id': item_id,
                                'nombre': nombres[item_type].get(str(item_id), str(item_id)),
                                'pendientes': [], 'enviados': [], 'saltados': [], 'ok': [], 'faltan': [],
                            })
                            item['pendientes'].append(uid)
                job['por_revisar'] = job['por_revisar'][len(lote):]
                job['revisados'] += len(lote)
                self._mass_save(job)
            if not job['por_revisar']:
                # Catalogos de cada forma: dan el estimado y el tope por llamada.
                for item in job['items'].values():
                    if item['type'] == 'form' and 'catalogos' not in item:
                        item['catalogos'] = self._mass_form_catalogos(item['id'])
                job['estado'] = 'listo'
                job['plan_listo_at'] = time.time()
        finally:
            self._mass_save(job, unlock=True, estado=True)
        return self._mass_summary(job, detalle=job['estado'] == 'listo')

    def _mass_sent_since(self, user_ids, key, since):
        """Usuarios a los que ya se les mando ese item (workflow u otro trabajo) desde since."""
        try:
            docs = self.cr.database[self.PERMISOS_ENVIOS_COLL].find(
                {'_id': {'$in': [int(u) for u in user_ids]}, f'envios.{key}': {'$gte': since}}, {'_id': 1})
            return {d['_id'] for d in docs}
        except Exception as e:
            print(f'No se pudo leer {self.PERMISOS_ENVIOS_COLL}: {e}')
            return set()

    def _mass_patch_share(self, item_id, user_ids):
        """
        Un solo PATCH con un item para varios usuarios. Va directo a do_patch: dispatch
        reintenta hasta 11 veces ante un 502, y en lote eso crearia duplicados.
        """
        net = self.lkf_api.network
        url = self.lkf_api.api_url.form['share_form']['url']
        data = simplejson.dumps({'objects': [{
            'owner': f'/api/infosync/user/{u}/',
            'perm': 'can_read_item',
            'file_shared': f'/api/infosync/item/{item_id}/',
        } for u in user_ids]})
        try:
            res = net.do_patch(url, data, use_jwt=net.settings.config.get('USE_JWT'))
            return res.get('status_code')
        except Exception as e:
            return f'error: {str(e)[:150]}'

    def _mass_form_catalogos(self, form_id):
        """Cuantos catalogos distintos usa una forma (cada uno es una base de CouchDB)."""
        try:
            fields = self.lkf_api.get_form_id_fields(form_id)
            if isinstance(fields, list) and fields and isinstance(fields[0], dict) and 'fields' in fields[0]:
                fields = fields[0]['fields']
            cats = {f['catalog'].get('catalog_id') for f in fields or []
                    if isinstance(f, dict) and isinstance(f.get('catalog'), dict)}
            return len({c for c in cats if c})
        except Exception as e:
            print(f'No se pudieron leer los catalogos de la forma {form_id}: {e}')
            return self.MASIVO_CATALOGOS_DESCONOCIDO

    def _mass_seg_por_usuario(self, item):
        """
        Segundos por usuario de un PATCH de este item: lo mayor entre el estimado por tipo
        y lo medido en llamadas 2xx anteriores del mismo item (una que no fue 2xx se corto
        y no sirve de medida).
        """
        if item['type'] == 'form':
            if 'catalogos' not in item:
                item['catalogos'] = self._mass_form_catalogos(item['id'])
            base, por_cat = self.MASIVO_SEG_USUARIO_FORMA
            est = base + por_cat * item['catalogos']
        else:
            est = self.MASIVO_SEG_USUARIO.get(item['type'], 2.0)
        medidos = [e['segundos'] / len(e['uids']) for e in item.get('enviados') or []
                   if e.get('uids') and e.get('segundos') and self._ok_status(e.get('status'))]
        return max([est] + medidos)

    def run_mass_share(self, job_id, intervalo=None, confirmar=False):
        """
        Manda UN item por llamada: un solo PATCH con los usuarios que lo necesitan, hasta
        lo que quepa en MASIVO_LLAMADA_MAX_SEG (el resto sale en la siguiente llamada).
        Entre un item y otro deben pasar `intervalo` segundos (MASIVO_INTERVALO): si se
        llama antes, no manda nada y responde cuanto falta; quien llama espera y vuelve a
        llamar. Un item para mas de MASIVO_AVISO_USUARIOS usuarios solo se manda con
        confirmar=True. Sin reintentos: el estado real lo da verify_mass_share.
        """
        intervalo = self.MASIVO_INTERVALO if intervalo is None else max(int(intervalo), 0)
        job = self._mass_lock(job_id, self.MASIVO_LOCK_SEG)
        if not job:
            return {'error': 'El trabajo no existe o otra corrida lo esta usando.', 'job_id': str(job_id)}
        if job['estado'] not in ('listo', 'corriendo', 'pausado', 'enviado'):
            self._mass_save(job, unlock=True)
            return self._mass_summary(job, msg=f"No se puede correr un trabajo en estado {job['estado']}.")
        if time.time() - (job.get('plan_listo_at') or 0) > self.MASIVO_PLAN_HORAS * 3600:
            self._mass_save(job, unlock=True)
            return self._mass_summary(job, msg='El plan tiene mas de 24 h: arma uno nuevo.')
        try:
            # Llamar run sobre un trabajo pausado es reanudarlo.
            job['estado'] = 'corriendo'
            self._mass_jobs().update_one({'_id': job['_id']}, {'$set': {'estado': 'corriendo'}})
            espera = (job.get('ultimo_envio_at') or 0) + intervalo - time.time()
            if espera > 0:
                res = self._mass_summary(job, msg=f'Intervalo entre items: espera {int(espera) + 1} s.')
                res['espera_seg'] = int(espera) + 1
                return res
            key = next((k for k in sorted(job['items'], key=lambda k: self._mass_orden(k, job['items']))
                        if job['items'][k]['pendientes']), None)
            if not key:
                job['estado'] = 'enviado'
                return self._mass_summary(job, msg='Todo enviado. Verifica en al menos 10 minutos.')
            item = job['items'][key]
            llave = f"share:{item['type']}:{item['id']}"
            ya = self._mass_sent_since(item['pendientes'], llave, job['created_at'])
            item['saltados'] += [u for u in item['pendientes'] if u in ya]
            pendientes = [u for u in item['pendientes'] if u not in ya]
            # Tope por tiempo: si el PATCH completo pasaria de MASIVO_LLAMADA_MAX_SEG, va
            # solo una parte y el resto se queda pendiente para la siguiente llamada.
            seg_usuario = self._mass_seg_por_usuario(item) if pendientes else 0
            tope = max(1, int(self.MASIVO_LLAMADA_MAX_SEG // seg_usuario)) if seg_usuario else len(pendientes)
            usuarios, resto = pendientes[:tope], pendientes[tope:]
            if len(usuarios) > self.MASIVO_AVISO_USUARIOS and not confirmar:
                item['pendientes'] = pendientes
                res = self._mass_summary(job, msg=(
                    f"{item['nombre']} va para {len(usuarios)} usuarios (mas de "
                    f"{self.MASIVO_AVISO_USUARIOS}): vuelve a llamar con confirmar=True."))
                res['requiere_confirmar'] = key
                return res
            item['pendientes'] = resto
            if usuarios:
                t = time.time()
                status = self._mass_patch_share(item['id'], usuarios)
                item['enviados'].append({'uids': usuarios, 'at': time.time(), 'status': status,
                                         'segundos': round(time.time() - t, 1)})
                job['ultimo_envio_at'] = time.time()
                if self._ok_status(status):
                    for uid in usuarios:
                        self._save_sends(uid, [llave])
            quedan = sum(1 for i in job['items'].values() if i['pendientes'])
            if not quedan:
                job['estado'] = 'enviado'
            res = self._mass_summary(job, msg=(
                f"{item['nombre']}: {len(usuarios)} usuarios en 1 llamada"
                + (f" ({len(resto)} siguen pendientes de este item, tope ~{self.MASIVO_LLAMADA_MAX_SEG} s). "
                   if resto else ". ")
                + (f'Quedan {quedan} items; siguiente en {intervalo} s.' if quedan
                   else 'Todo enviado. Verifica en al menos 10 minutos.')))
            res['espera_seg'] = intervalo if quedan else 0
            return res
        finally:
            self._mass_save(job, unlock=True, estado=True)

    def verify_mass_share(self, job_id, max_seconds=90):
        """
        Revisa quien ya tiene cada item, con una lectura por item (item/{id}/get_users).
        Solo cuenta los envios de hace mas de MASIVO_VERIFICAR_MIN. No reenvia nada.
        """
        job = self._mass_lock(job_id, max_seconds + 300)
        if not job:
            return {'error': 'El trabajo no existe o otra corrida lo esta usando.', 'job_id': str(job_id)}
        try:
            t0 = time.time()
            limite = time.time() - self.MASIVO_VERIFICAR_MIN * 60
            esperando = 0
            for key in sorted(job['items']):
                item = job['items'][key]
                revisados = set(item['ok']) | set(item['faltan'])
                por_revisar = {u for e in item['enviados'] if e['at'] <= limite for u in e['uids']} - revisados
                esperando += len({u for e in item['enviados'] if e['at'] > limite for u in e['uids']} - revisados)
                if not por_revisar:
                    continue
                if time.time() - t0 > max_seconds:
                    return self._mass_summary(job, msg='Fin de la tanda; vuelve a llamar para seguir verificando.')
                res = self.lkf_api.get_form_users(item['id'], format_response=False)
                if not self._ok_status(res.get('status_code')):
                    continue
                data = res.get('data') or []
                data = [data] if isinstance(data, dict) else data
                tienen = {u.get('id') for u in data if isinstance(u, dict)}
                item['ok'] += sorted(u for u in por_revisar if u in tienen)
                item['faltan'] += sorted(u for u in por_revisar if u not in tienen)
                self._mass_save(job)
            pendientes = sum(len(i['pendientes']) for i in job['items'].values())
            if job['estado'] == 'enviado' and not esperando and not pendientes:
                job['estado'] = 'terminado'
            msg = f'{esperando} envios aun no cumplen {self.MASIVO_VERIFICAR_MIN} min.' if esperando else None
            return self._mass_summary(job, detalle=True, msg=msg)
        finally:
            self._mass_save(job, unlock=True, estado=True)

    def resend_mass_share(self, job_id):
        """Regresa a pendientes lo que la verificacion marco como faltante (decision manual)."""
        job = self._mass_lock(job_id, 60)
        if not job:
            return {'error': 'El trabajo no existe o otra corrida lo esta usando.', 'job_id': str(job_id)}
        try:
            for item in job['items'].values():
                item['pendientes'] += item['faltan']
                item['faltan'] = []
            if job['estado'] in ('enviado', 'terminado'):
                job['estado'] = 'corriendo'
            job['plan_listo_at'] = time.time()
            return self._mass_summary(job, detalle=True, msg='Faltantes regresados a pendientes.')
        finally:
            self._mass_save(job, unlock=True, estado=True)

    def pause_mass_share(self, job_id):
        """La corrida en curso se detiene antes del siguiente PATCH."""
        self._mass_jobs().update_one({'_id': ObjectId(job_id)}, {'$set': {'estado': 'pausado', 'updated_at': time.time()}})
        job = self._mass_job(job_id)
        return self._mass_summary(job, msg='Pausado.') if job else {'error': 'El trabajo no existe.'}

    def get_mass_share(self, job_id, detalle=True):
        job = self._mass_job(job_id)
        return self._mass_summary(job, detalle=detalle) if job else {'error': 'El trabajo no existe.'}

    def _get_user_menu_record(self, user_id):
        query = [
            {"$match": {
                "form_id": self.MENUS_FORM,
                "deleted_at": {"$exists": False},
                f"answers.{self.USUARIOS_OBJ_ID}.{self.menu_form_fields['usuario_id']}": user_id
            }},
            {"$sort": {"_id": -1}},
            {"$limit": 1},
            {"$project": {
                "_id": 1,
                "elementos": f"$answers.{self.menu_form_fields['elementos']}"
            }}
        ]
        data = self.format_cr(self.cr.aggregate(query), get_one=True, labels_off=True)
        return data

    def get_my_menu_keys(self):
        """
        Keys de menú del usuario que llama (las de su registro en CONFIGURACION_MENUS), nunca las de
        otro usuario. Es lo que el front necesita para mostrar u ocultar piezas (pestañas, botones);
        a diferencia de menus_admin.get_user_menu_items, este se comparte con todos (va en menus.py)
        porque no permite consultar a nadie más: el usuario sale del JWT.
        """
        record = self._get_user_menu_record(self.user.get('user_id'))
        key_field = self.menu_form_fields['key']
        item_keys = []
        for elemento in (record or {}).get('elementos') or []:
            key = (elemento.get(self.MENUS_CATALOG_OBJ_ID) or {}).get(key_field)
            key = self.unlist(key) if key else None
            if key:
                item_keys.append(key)
        return {"item_keys": item_keys}

    # ------------------------------------------------------------------
    # Menús por rol (2611-1649)
    # El rol del usuario sale de su empleado (grupo Roles de
    # configuracion_areas_y_empleados); los menús de cada rol viven en la
    # forma configuracion_menus_rol. Reaplicar lo hace el front usuario por
    # usuario con save_user_menu_items (dispara el workflow de permisos).
    # ------------------------------------------------------------------

    def _menus_rol_catalog_names(self):
        """Nombres del catálogo `rol`, sin repetir."""
        data = self.lkf_api.search_catalog(self.ROL_CAT_ID, {"selector": {}, "limit": 10000}) or []
        names = {(item.get(self.f['rol']) or '').strip() for item in data}
        return sorted(n for n in names if n)

    def _menus_rol_keys_by_rol(self):
        """Keys de menú guardadas por rol; si un rol tiene varios registros gana el más nuevo."""
        if not self.MENUS_ROL_FORM:
            return {}
        query = [
            {"$match": {"form_id": self.MENUS_ROL_FORM, "deleted_at": {"$exists": False}}},
            {"$sort": {"_id": -1}},
            {"$project": {
                "_id": 1,
                "rol": f"$answers.{self.ROL_CAT_OBJ_ID}.{self.f['rol']}",
                "elementos": f"$answers.{self.menu_form_fields['elementos']}",
            }},
        ]
        keys_by_rol = {}
        for record in self.cr.aggregate(query):
            rol = record.get('rol')
            if isinstance(rol, list):
                rol = rol[0] if rol else None
            if not rol or rol in keys_by_rol:
                continue
            keys = []
            for elemento in record.get('elementos') or []:
                item = elemento.get(self.MENUS_CATALOG_OBJ_ID) or {}
                key = item.get(self.menu_form_fields['key'])
                key = key[0] if isinstance(key, list) and key else key
                if key and key not in keys:
                    keys.append(key)
            keys_by_rol[rol] = {"record_id": str(record['_id']), "item_keys": keys}
        return keys_by_rol

    def _menus_rol_user_ids_by_rol(self):
        """
        user_ids por rol según el empleado (configuracion_areas_y_empleados).
        El obj_id del catálogo que envuelve al rol cambia entre cuentas, así
        que se busca el campo `rol` dentro de cualquier valor del item.
        """
        acc = self.Accesos
        query = [
            {"$match": {
                "form_id": acc.CONF_AREA_EMPLEADOS,
                "deleted_at": {"$exists": False},
                f"answers.{acc.Employee.f['roles_grupo']}.0": {"$exists": True},
            }},
            {"$project": {
                "_id": 0,
                "user_id": f"$answers.{acc.EMPLOYEE_OBJ_ID}.{acc.employee_fields['user_id_id']}",
                "roles": f"$answers.{acc.Employee.f['roles_grupo']}",
            }},
        ]
        users_by_rol = {}
        for record in self.cr.aggregate(query):
            user_id = record.get('user_id')
            if isinstance(user_id, list):
                user_id = user_id[0] if user_id else None
            try:
                user_id = int(user_id)
            except (TypeError, ValueError):
                continue
            for item in record.get('roles') or []:
                for value in (item or {}).values():
                    rol = value.get(self.f['rol']) if isinstance(value, dict) else None
                    if rol:
                        users = users_by_rol.setdefault(rol, [])
                        if user_id not in users:
                            users.append(user_id)
        return users_by_rol

    def list_menu_roles(self):
        """
        Roles con sus menús y sus usuarios (por empleado), para la pestaña
        Roles de Configuración › Menús.
        """
        if not self.MENUS_ROL_FORM:
            return {"error": "Falta instalar la forma Configuracion Menus Rol del módulo base."}
        keys_by_rol = self._menus_rol_keys_by_rol()
        users_by_rol = self._menus_rol_user_ids_by_rol()
        names = set(self._menus_rol_catalog_names()) | set(keys_by_rol) | set(users_by_rol)
        roles = []
        for rol in sorted(names, key=lambda n: n.lower()):
            saved = keys_by_rol.get(rol)
            roles.append({
                "rol": rol,
                "configured": bool(saved),
                "item_keys": saved["item_keys"] if saved else [],
                "user_ids": sorted(users_by_rol.get(rol, [])),
            })
        return roles

    def save_rol_menu_items(self, rol, item_keys):
        """Reemplaza los menús de un rol (forma configuracion_menus_rol). No toca a los usuarios."""
        if not self.MENUS_ROL_FORM:
            return {"error": "Falta instalar la forma Configuracion Menus Rol del módulo base."}
        rol = (rol or '').strip()
        if not rol:
            return {"error": "Falta el rol."}
        details_menus = self.get_format_user_menus(filter_keys=item_keys) if item_keys else []
        elementos = [{
            f"{self.MENUS_CATALOG_OBJ_ID}": {
                self.menu_form_fields['menu']: menu['menu'],
                self.menu_form_fields['seccion']: menu['seccion'],
                self.menu_form_fields['elemento']: menu['elemento'],
                self.menu_form_fields['key']: [menu['key']],
                self.menu_form_fields['plataforms']: [menu['plataforms']],
            }
        } for menu in details_menus]

        metadata = self.lkf_api.get_metadata(form_id=self.MENUS_ROL_FORM)
        metadata['answers'] = {
            self.ROL_CAT_OBJ_ID: {self.f['rol']: rol},
            self.menu_form_fields['elementos']: elementos,
        }
        existing = self._menus_rol_keys_by_rol().get(rol)
        if existing:
            metadata['_id'] = existing['record_id']
            return self.net.patch_forms_answers(metadata)
        return self.lkf_api.post_forms_answers(metadata)

    def get_menus_x_users(self, user_ids=None):
        """
        Trae usuarios con registro en CONFIGURACION_ACCESOS (legacy) y sus
        menus asignados -- todos (via self.Accesos.get_users_ids) o solo los
        indicados en user_ids.
        """
        target_ids = user_ids if user_ids is not None else self.Accesos.get_users_ids()
        if not target_ids:
            return []

        query = [
            {"$match": {
                "form_id": self.Accesos.CONF_ACCESOS,
                "deleted_at": {"$exists": False},
                f"answers.{self.Accesos.EMPLOYEE_OBJ_ID}.{self.Accesos.mf['id_usuario']}": {'$in': target_ids}
            }},
            {"$project": {
                "_id": 0,
                "username": f"$answers.{self.Accesos.EMPLOYEE_OBJ_ID}.{self.Accesos.mf['username']}",
                "user_id": f"$answers.{self.Accesos.EMPLOYEE_OBJ_ID}.{self.Accesos.mf['id_usuario']}",
                "menus": f"$answers.{self.Accesos.conf_accesos_fields['menus']}",
            }},
            {"$group": {
                "_id": "$username",
                "user_id": {"$first": "$user_id"},
                "menus":   {"$first": "$menus"},
            }},
            {"$project": {
                "_id": 0,
                "username": "$_id",
                "user_id": 1,
                "menus": 1,
            }}
        ]
        return self.format_cr(self.cr.aggregate(query))

    def _process_legacy_user(self, user, dry_run):
        """
        Migra un solo usuario de CONFIGURACION_ACCESOS (legacy) a
        CONFIGURACION_MENUS. No comparte estado mutable con otros hilos (cada
        llamada arma su propio `metadata`/`answers`), para poder correrse
        dentro de un ThreadPoolExecutor sin condiciones de carrera.
        """
        username = user['username']
        user_id = self.unlist(user['user_id'])
        menus = user['menus'] or []

        new_menus = []
        for menu in menus:
            new_menus.extend(self.Accesos.PERMISSION_MODULE_MAP.get(menu, []))
        details_menus = self.Accesos.get_format_user_menus(filter_keys=new_menus)

        clear_menus = []
        for menu in details_menus:
            clear_menus.append({
                f"{self.MENUS_CATALOG_OBJ_ID}": {
                    self.menu_form_fields['menu']: menu['menu'],
                    self.menu_form_fields['seccion']: menu['seccion'],
                    self.menu_form_fields['elemento']: menu['elemento'],
                    self.menu_form_fields['key']: [menu['key']],
                    self.menu_form_fields['plataforms']: [menu['plataforms']],
                }
            })

        answers = {
            self.USUARIOS_OBJ_ID: {
                self.menu_form_fields['username']: username,
                self.menu_form_fields['usuario_id']: [user_id],
            },
            self.menu_form_fields['elementos']: clear_menus,
        }

        existing = self._get_user_menu_record(user_id)
        existing_id = existing.get('_id') if existing else None
        action = "update" if existing_id else "create"

        if dry_run:
            return {
                "user_id": user_id,
                "username": username,
                "action": action,
                "menu_count": len(clear_menus),
            }

        metadata = self.lkf_api.get_metadata(form_id=self.MENUS_FORM)
        metadata.update({'answers': answers})
        if existing_id:
            metadata['_id'] = existing_id
            res = self.net.patch_forms_answers(metadata)
        else:
            metadata.pop('_id', None)
            res = self.lkf_api.post_forms_answers(metadata)
        return {
            "user_id": user_id,
            "username": username,
            "action": action,
            "status_code": res.get('status_code'),
            "error": res.get('json') or res.get('content'),
        }

    def migrate_legacy_menus(self, user_ids=None, dry_run=False):
        """
        Migra CONFIGURACION_ACCESOS (legacy) a CONFIGURACION_MENUS para todos
        los usuarios con registro legacy (o solo los indicados en user_ids).
        Actualiza el registro existente si el usuario ya tenia uno en
        CONFIGURACION_MENUS, en vez de crear uno duplicado (ver
        clave10_menus_registro_duplicado_ultimo_gana).

        Corre un usuario a la vez tarda lo mismo sin importar cuantos
        usuarios se pidan (costo fijo alto por invocacion) mas 1
        search_catalog secuencial por usuario -- con cuentas grandes esto
        choca con el mismo timeout de gateway que resync_all_permissions.
        Se paralela por usuario igual que esa funcion.
        """
        menus_x_user = self.get_menus_x_users(user_ids=user_ids)

        results = []
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(self._process_legacy_user, user, dry_run): user
                for user in menus_x_user
            }
            for future in as_completed(futures):
                user = futures[future]
                try:
                    results.append(future.result())
                except Exception as e:
                    results.append({
                        "user_id": self.unlist(user.get('user_id')),
                        "username": user.get('username'),
                        "action": "error",
                        "error": str(e),
                    })

        return results

    def slugify(self, text, sep='-'):
        """
        Convierte un texto en un slug,
        reemplazando espacios y caracteres especiales.
        """
        text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode('ascii')
        text = re.sub(r'[^\w\s-]', '', text.lower().strip())
        return re.sub(r'[\s_-]+', sep, text)


from linkaform_api import  upload_file

#fields_no_update = ['post_status', 'next_cut_week', 'cut_week', 'cycle_group', 'ready_year_week']

class CargaUniversal(Base):


    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):

        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)

        self.f.update({
            'field_id_xls':'5e32fae308a46b2ea5fbde86',
            'field_id_catalog_form_detail':'5d810a982628de5556500d56',
            'field_id_zip':'5e32fa34a6d1e315fe80f845',
            'field_id_status':'5e32fbb498849f475cfbdca2',
            'field_id_error_records':'5e32fbb498849f475cfbdca3',
            'field_id_comentarios':'5e32fbb498849f475cfbdca4',
            'fields_no_update':[]
        })


        self.field_id_comentarios = self.f['field_id_comentarios']
        self.field_id_catalog_form = self.CATALOGO_FORMAS_CAT_OBJ_ID
        self.field_id_catalog_form_detail = self.f['field_id_catalog_form_detail']
        self.field_id_error_records = self.f['field_id_error_records']
        self.field_id_status = self.f['field_id_status']
        self.field_id_xls = self.f['field_id_xls']
        self.field_id_zip = self.f['field_id_zip']
        self.fields_no_update = self.f['fields_no_update']
        self.upfile = upload_file.LoadFile(settings)

    def carga_doctos_records(self, records, pos_field_dict, files_dir, nueva_ruta, id_forma_seleccionada, dict_catalogs, group_records):
            self.field_id_error_records = '5e32fbb498849f475cfbdca3'
            metadata_form = self.lkf_api.get_metadata(form_id=id_forma_seleccionada )
            # Necesito un diccionario que agrupe los registros que se crearán y los que están en un grupo repetitivo y pertenecen a uno principal
            file_records = [i for i in pos_field_dict if pos_field_dict[i]['field_type'] in ('file','images')]
            print("++++ file_records",file_records)
            # Agrego información de la carga
            metadata_form.update({'properties': {"device_properties":{"system": "SCRIPT","process":"Carga Universal", "accion":'CREA Y ACTUALIZA REGISTROS DE CUALQUIER FORMA', "folio carga":self.current_record['folio'], "archive":"carga_documentos_a_forma.py"}}})
            metadata = None
            print("***** Empezando con la carga de documentos *****")
            resultado = {'creados':0,'error':0,'actualizados':0, 'no_update':0}
            answers = {}
            total_rows = len(records)
            subgrupo_errors = []
            dict_records_to_multi = {'create': [], 'update': []}
            dict_records_copy = {'create': [], 'update': {}}
            list_cols_for_upload = list( pos_field_dict.keys() )
            for p, record in enumerate(records):
                print("=========================================== >> Procesando renglon:",p)
                if p in subgrupo_errors:
                    error_records.append(record+['',])
                    continue
                # Recorro la lista de campos de tipo documento para determinar si el contenido en esa posición está dentro del zip de carga
                no_en_zip = [record[i] for i in file_records if record[i] and record[i] not in files_dir]
                new_record = [record[i] for i in self.not_groups if record[i] and i in list_cols_for_upload]
                if new_record and p != 0:
                    if metadata.get('answers',{}):
                        proceso = self.crea_actualiza_record(metadata, self.existing_records, error_records, records, sets_in_row, dict_records_to_multi, dict_records_copy, self.ids_fields_no_update)
                        if proceso:
                            resultado[proceso] += 1
                    answers = {}
                if new_record:
                    sets_in_row = {p: group_records[p]}
                if no_en_zip:
                    docs_no_found = ''
                    docs_no_found += ', '.join([str(a) for a in no_en_zip if a])
                    error_records.append(record+['Los documentos %s no se encontraron en el Zip'%(docs_no_found),])
                    resultado['error'] += 1
                    if new_record:
                        subgrupo_errors = group_records[p]
                        metadata = metadata_form.copy()
                        metadata.update({'answers': {}})
                    continue

                answers = self.procesa_row(pos_field_dict, record, files_dir, nueva_ruta, id_forma_seleccionada, answers, p, dict_catalogs)
                print('answers', answers)
                if new_record:
                    if self.folio_manual and not record[0]:
                        error_records.append(record+['La forma tiene configurado el folio manual por lo que el registro requiere un número de Folio'])
                        resultado['error'] += 1
                        subgrupo_errors = group_records[p]
                        continue
                    metadata = metadata_form.copy()
                    metadata.update({'answers': answers})
                    if self.folio_manual or (self.header_dict.get('folio') and self.header_dict['folio'] == 0):
                        metadata.update({'folio':str(record[0])})
                if p == total_rows-1:
                    if metadata == None:
                        metadata = metadata_form.copy()
                        metadata.update({'answers': answers})
                        sets_in_row = {
                            0: list(group_records.keys())
                        }
                    proceso = self.crea_actualiza_record(metadata, self.existing_records, error_records, records, sets_in_row, dict_records_to_multi, dict_records_copy, self.ids_fields_no_update)
                    if proceso:
                        resultado[proceso] += 1
            print('***************dict_records_to_multi update=',dict_records_to_multi['update'])
            #print('***************dict_records_copy=',dict_records_copy)
            #dict_sets_in_row = {}
            if dict_records_to_multi['create']:
                dict_sets_in_row = {x: list_create['sets_in_row'] for x, list_create in enumerate(dict_records_to_multi['create'])}
                response_multi_post = self.lkf_api.post_forms_answers_list(dict_records_to_multi['create'])
                print('===== response_multi_post:', response_multi_post)
                for x, dict_res in enumerate(response_multi_post):
                    sets_in_row = dict_sets_in_row[x]
                    res_status = dict_res.get('status_code', 300)
                    if res_status < 300:
                        resultado['creados'] += 1
                    else:
                        resultado['error'] += 1
                        msg_error_sistema = self.arregla_msg_error_sistema(dict_res)
                        for g in sets_in_row:
                            s = sets_in_row[g]
                            error_records.append(dict_records_copy['create'][g]+[msg_error_sistema,])
                            for dentro_grupo in s:
                                error_records.append(dict_records_copy['create'][dentro_grupo]+['',])
            if dict_records_to_multi['update']:
                #dict_sets_in_row = {x: list_create['sets_in_row'] for x, list_create in enumerate(dict_records_to_multi['update'])}
                response_bulk_patch = self.lkf_api.bulk_patch(dict_records_to_multi['update'], id_forma_seleccionada, threading=True)
                print('===== response_bulk_patch=',response_bulk_patch)
                for f in response_bulk_patch:
                    dict_res = response_bulk_patch[ f ]
                    sets_in_row = dict_records_copy['update'][f]
                    res_status = dict_res.get('status_code', 300)
                    if res_status < 300:
                        resultado['actualizados'] += 1
                    else:
                        resultado['error'] += 1
                        msg_error_sistema = self.arregla_msg_error_sistema(dict_res)
                        for g in sets_in_row:
                            s = sets_in_row[g]
                            error_records.append(records[g]+[msg_error_sistema,])
                            for dentro_grupo in s:
                                error_records.append(records[dentro_grupo]+['',])
            try:
                if files_dir:
                    # Elimino todos los archivos después de que ya los procesé
                    for file_cargado in files_dir:
                        os.remove(os.path.join(nueva_ruta, file_cargado))
                    #os.remove(nueva_ruta+file)
                    shutil.rmtree(nueva_ruta)
            except Exception as e:
                print("********************* exception borrado",e)
                return False
            if not resultado['error']:
                if self.current_record['answers'].get(self.field_id_error_records):
                    sin_file_error = self.current_record['answers'].pop(self.field_id_error_records)
                if not resultado['creados'] and not resultado['actualizados']:
                    return self.update_status_record('error', msg_comentarios='Registros Creados: %s, Actualizados: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['no_update'])))
                else:
                    return self.update_status_record('carga_terminada', msg_comentarios='Registros Creados: %s, Actualizados: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['no_update'])))
            else:
                if error_records:
                    if self.record_id:
                        self.current_record['answers'].update( self.lkf_api.make_excel_file(self.header + ['error',], error_records, self.current_record['form_id'], self.field_id_error_records) )
                    else:
                        error_file = self.lkf_api.make_excel_file(self.header + ['error',], error_records, None, self.field_id_error_records, is_tmp=True)
                        dict_respuesta = {
                            'error': 'Registros Creados: {}, Actualizados: {}, Erroneos: {}, No actualizados por información igual: {}'.format( resultado['creados'], resultado['actualizados'], resultado['error'], resultado['no_update'] )
                        }
                        dict_respuesta.update(error_file)
                        return dict_respuesta
                return self.update_status_record('error', msg_comentarios='Registros Creados: %s, Actualizados: %s, Erroneos: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['error']), str(resultado['no_update'])))
            return True
        # except Exception as e:
        #     print("------------------- error:",e)
        #     return self.update_status_record(current_record, record_id, 'error', msg_comentarios='Ocurrió un error inesperado, favor de contactar a soporte')

    def crea_directorio_temporal(self, nueva_ruta):
        try:
            if not os.path.exists(str(nueva_ruta)):
                os.makedirs(str(nueva_ruta),0o777)
                os.chdir(str(nueva_ruta))
            else:
                shutil.rmtree(nueva_ruta)
                os.makedirs(str(nueva_ruta),0o777)
                os.chdir(str(nueva_ruta))
            return True
        except Exception as e:
            print('############ error al crear directorio temporal=',str(e))
            return False

    def arregla_msg_error_sistema(self, response):
        try:
            msg_err_arr = []
            data_str_err = ''
            if response.get('status_code', 0) == 400:
                data_str_err = "Formato incorrecto:"
            for msg_fin in response.get('json',{}):
                info_json = response['json'][msg_fin]
                msgs = info_json.get('msg', [])
                if msgs:
                    msg_err = self.strip_special_characters(msgs[0])
                    label_err = info_json.get('label')
                    msg_err_arr.append(str(msg_err+':'+label_err))
                else:
                    for i_err in info_json:
                        info_i = info_json[i_err]
                        for id_group in info_i:
                            info_group = info_i[id_group]
                            msg_err = self.strip_special_characters(info_group['msg'][0])
                            label_err = info_group['label']
                            msg_err_arr.append('SET {0}:: {1} - {2}'.format(i_err, msg_err, label_err))
            if msg_err_arr:
                data_str_err = self.list_to_str(msg_err_arr)
        except Exception as e:
            print('response', response)
            print('Exception =  ', e)
            data_str_err = "Ocurrió un error desconocido favor de contactar a soporte"
            error_json = response.get('json',{}).get('error','')
            if error_json:
                data_str_err = error_json
        return data_str_err

    def query_busca_records(self, form_id, folio):
        if type(folio) == list:
            query = {'form_id':  form_id, 'deleted_at' : {'$exists':False},
                'folio':{'$in':folio}}
        else:
            query = {'form_id':  form_id, 'deleted_at' : {'$exists':False},
                'folio':self.strip_special_characters(folio)}
        select_columns = {'folio':1,'user_id':1,'form_id':1, 'answers':1,'_id':1,'connection_id':1}
        return query, select_columns

    def get_records_existentes(self, form_id, folios, extra_params={}):
        query, select_columns = self.query_busca_records(form_id, folios)
        if extra_params:
            query.update(extra_params)
        record = self.cr.find(query, select_columns)
        existentes = {rec['folio']:rec for rec in record}
        return existentes

    def make_header_dict(self, header):
        ### Return the directory with
        ### the column name : column number
        header_dict = {}
        for position in range(len(header)):
            text_col = header[position].lower().replace(' ' ,'_')
            if text_col == 'folio' and position > 0:
                text_col = 'folio__enCampo'
            header_dict[text_col] = position
        return header_dict

    def procesa_zip(self, current_record, record_id):
        ruta_destino = "/tmp/"
        filetmp = random.randint(0, 1000)
        nuevo_directorio = "cargafiles_"+str(filetmp)+"/"
        nueva_ruta = ruta_destino + nuevo_directorio
        directorio_temporal = self.crea_directorio_temporal(nueva_ruta)
        if directorio_temporal:
            os.chdir(nueva_ruta)
            ruta_zip = current_record['answers'][self.field_id_zip][0]['file_url']
            fileoszip = wget.download(ruta_zip,nueva_ruta)
            path, file = os.path.split(fileoszip)
            archivo_zip = zipfile.ZipFile(nueva_ruta+file)
            for archivo in archivo_zip.namelist():
                archivo_zip.extract(archivo, nueva_ruta)
            archivo_zip.close()
            return nueva_ruta, archivo_zip, file
        else:
            print("-------- error: No se pudo generar el directorio temporal")
            return self.update_status_record( 'error', msg_comentarios='Ocurrió un error inesperado, favor de contactar a soporte')

    def procesa_row(self, pos_field_dict, record, files_dir, nueva_ruta, id_forma_seleccionada, answers, p, dict_catalogs):
        error = []
        grupo_repetitivo = {}
        fields_to_find_catalog = {}
        for pos in pos_field_dict:
            field = pos_field_dict[pos]
            #print('---------- field label = {} default_value = {}'.format(field['label'], field.get('default_value')))
            if not record[pos] and field.get('default_value'):
                record[pos] = field['default_value']
            if record[pos] or record[pos] == 0:
                if field['field_type'] in ('images','file','files','signature'):
                    res_upload_docto = self.upload_docto(nueva_ruta, record[pos], id_forma_seleccionada, field['field_id'])
                    print("+++ res_upload_docto:",res_upload_docto)
                    if res_upload_docto.get('error'):
                        error.append('Ocurrió un error al cargar el documento %s'%(str(record[pos])))
                    else:
                        if field['field_type'] in ('images', 'files'):
                            field_add = {field['field_id']: [res_upload_docto]}
                        else:
                            field_add = {field['field_id']: res_upload_docto}
                        if field['group']:
                            group_id = field.get('group').get('group_id')
                            if not grupo_repetitivo.get(group_id):
                                grupo_repetitivo.update({group_id: {}})
                            grupo_repetitivo[group_id].update(field_add)
                        else:
                            answers.update(field_add)
                elif field['field_type'] == 'catalog-select':
                    catalog_field_id = field.get('catalog',{}).get('catalog_field_id','')
                    if not fields_to_find_catalog.get(catalog_field_id):
                        fields_to_find_catalog.update({catalog_field_id:[]})
                    fields_to_find_catalog[catalog_field_id].append({field['field_id']: {'$eq': record[pos]}})
                else:
                    if field['field_type'] == "date":
                        try:
                            record[pos] = record[pos].strftime("%Y-%m-%d")
                        except:
                            try:
                                if not re.match(r"(\d{4}-\d{2}-\d{2})", record[pos]):
                                    error.append('Formato de fecha incorrecto: '+field['label'])
                            except:
                                error.append('Formato de fecha incorrecto: '+field['label'])
                    elif field['field_type'] == "datetime":
                        try:
                            record[pos] = record[pos].strftime("%Y-%m-%d %H:%M:%S")
                        except:
                            if not re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", record[pos]):
                                error.append('Formato de fecha y hora incorrecto: '+field['label'])
                    elif field['field_type'] == "time":
                        try:
                            record[pos] = record[pos].strftime("%H:%M:%S")
                        except:
                            if not re.match(r"(\d{2}:\d{2}:\d{2})", record[pos]):
                                error.append('Formato de hora incorrecto: '+field['label'])
                    elif field['field_type'] == "email":
                        email_validate = re.match(r"(^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$)", record[pos])
                        if not email_validate:
                            error.append('La estructura del email no es correcta: '+field['label'])
                    elif field['field_type'] == "checkbox":
                        optsXls = [opCheck.lower().strip().replace(' ', '_') for opCheck in str(record[pos]).split(',')]
                        optsAcepted = [ option['value'] for option in field['options'] ]
                        esta_en_opciones = True
                        for opxls in optsXls:
                            if opxls not in optsAcepted:
                                esta_en_opciones = False
                                break
                        if esta_en_opciones:
                            str_opts = ''
                            str_opts += ', '.join([a for a in optsXls if a])
                            record[pos] = str_opts
                        else:
                            error.append('Alguna de las opciones no esta dentro de los valores definidos: '+field['label'])
                    elif field['field_type'] in ["radio","select"]:
                        record_value = record[pos].lower().replace(' ' ,'_')
                        esta_en_opciones = False
                        for option in field['options']:
                            if record_value == option['value']:
                                esta_en_opciones = True
                                break
                        if esta_en_opciones:
                            record[pos] = record_value
                        else:
                            error.append('La opcion no esta dentro de los valores definidos: '+field['label'])
                    elif field['field_type'] in ["text", "textarea", "description"]:
                        #if isinstance(record[pos], types.UnicodeType):
                        try:
                            record[pos] = record[pos].decode('utf-8')
                        except:
                            pass
                    elif field['field_type'] == "integer":
                        try:
                            record[pos] = int(record[pos])
                        except:
                            error.append('No es posible convertir una cadena a entero: '+field['label'])
                    elif field['field_type'] == "decimal":
                        try:
                            record[pos] = float(record[pos])
                        except:
                            error.append('No es posible convertir una cadena a decimal: '+field['label'])
                    # if isinstance(pos, types.IntType):
                    #     if isinstance(record[pos], types.UnicodeType):
                    #         record[pos] = record[pos].decode('utf-8')
                    if field['group']:
                        group_id = field.get('group').get('group_id')
                        if not grupo_repetitivo.get(group_id):
                            grupo_repetitivo.update({group_id: {}})
                        grupo_repetitivo[group_id].update(self.lkf_api.make_infosync_json(record[pos], field, best_effort=True))
                    else:
                        answers.update(self.lkf_api.make_infosync_json(record[pos], field, best_effort=True))
        if fields_to_find_catalog:
            for id_cat in dict_catalogs:
                cont_cat = dict_catalogs[id_cat]
                filter_catalog = fields_to_find_catalog.get(id_cat,[])
                filter_in_catalog = cont_cat.get('catalog',{}).get('filters',{})
                if filter_in_catalog:
                    #print("----- filter_in_catalog:",filter_in_catalog)
                    filter_catalog.extend(filter_in_catalog['$and'])
                if filter_catalog:
                    catalog_id = cont_cat.get('catalog',{}).get('catalog_id','')
                    #print("+++++ filter_catalog:",filter_catalog)
                    #row_catalog = cat_utils.get_row_by_selector(catalog_id, {'$and':filter_catalog})
                    mango_query = {"selector":
                        {"answers":
                            {"$and":filter_catalog}
                        },
                        "limit":20,"skip":0}
                    row_catalog = self.lkf_api.search_catalog( catalog_id, mango_query )
                    if row_catalog:
                        catalog_fields = cont_cat.get('catalog_fields',[])
                        view_fields = cont_cat.get('catalog',{}).get('view_fields',[])
                        dict_row_catalog = row_catalog[0]
                        dict_record_catalog_to_save = {}
                        for id_field_catalog in dict_row_catalog:
                            content_catalog = dict_row_catalog[id_field_catalog]
                            if id_field_catalog in view_fields:
                                dict_record_catalog_to_save.update({id_field_catalog: content_catalog})
                            elif id_field_catalog in catalog_fields:
                                if type(content_catalog) == list and content_catalog and type(content_catalog[0]) == dict and content_catalog[0].get('file_url'):
                                    content_catalog = content_catalog[0]
                                dict_record_catalog_to_save.update({id_field_catalog: [content_catalog]})
                        if cont_cat['group']:
                            group_id = cont_cat.get('group').get('group_id')
                            if not grupo_repetitivo.get(group_id):
                                grupo_repetitivo.update({group_id: {}})
                            grupo_repetitivo[group_id].update({id_cat:dict_record_catalog_to_save})
                        else:
                            answers.update({id_cat:dict_record_catalog_to_save})
                    else:
                        print('----- No se encontro info en el catalogo con el filtro = ',mango_query)
                        error.append('No se encontro informacion en el catalogo '+cont_cat['label'])
        if grupo_repetitivo:
            for id_g in grupo_repetitivo:
                cont_g = grupo_repetitivo[id_g]
                if answers.get(id_g):
                    answers[id_g].append(cont_g)
                else:
                    answers.update({id_g: [cont_g]})
        if error:
            #print("---------error:",error)
            msg_errores_row = ''
            #msg_errores_row += ', '.join([str(a) for a in error if a])
            for a in error:
                if a:
                    # if isinstance(a, types.UnicodeType):
                    #     a = a.decode('utf-8')
                    msg_errores_row += (a+', ')
            answers.update({'error': 'Registro con errores'})
            if not answers.get('dict_errors'):
                answers.update({'dict_errors':{}})
            answers['dict_errors'].update({p: msg_errores_row})
        # print("\n\n *** *** *** *** answers =",answers)
        # stop
        return answers

    def get_diff_values(self, current_values, new_values, ids_to_compare):
        values_to_update = {}
        for i in ids_to_compare:
            v1 = current_values.get(i)
            if type(v1) == str:
                v1 = str(v1.encode('utf-8'))
            v2 = new_values.get(i)
            if v2 and (v1 != v2):
                values_to_update.update({i: v2})
        return values_to_update

    def crea_actualiza_record(self, metadata, existing_records, error_records, records, sets_in_row, dict_records_to_multi, dict_records_copy, ids_fields_no_update):
        if metadata.get('answers',{}).get('error',''):
            print('----- sets_in_row',sets_in_row)
            dict_errors = metadata.get('answers',{}).get('dict_errors',{})
            for g in sets_in_row:
                s = sets_in_row[g]
                error_records.append(records[g]+[dict_errors.get(g,''),])
                for dentro_grupo in s:
                    error_records.append(records[dentro_grupo]+[dict_errors.get(dentro_grupo,''),])
            proceso = 'error'
        else:
            folio = metadata.get('folio','')

            if folio and existing_records.get(folio):
                info_to_send = existing_records[folio]

                # Reviso si hubo diferencia entre el registro y los nuevos valores
                ids_to_validate_update = list( set(metadata['answers'].keys()) - set(ids_fields_no_update) )
                values_to_update = self.get_diff_values( info_to_send.get('answers',{}), metadata['answers'], ids_to_validate_update)

                if values_to_update:
                    #dict_records_copy['update'][ folio ] = sets_in_row
                    info_to_send.update({
                        'geolocation': metadata.get('geolocation',[]),
                        'geolocation_method': metadata.get('geolocation_method',{}),
                        'properties': metadata.get('properties',{})
                        })
                    info_to_send['answers'].update( metadata['answers'] )
                    print("***************** record to update", info_to_send)
                    #info_to_send.update({'folios': [folio,]})

                    # if info_to_send.get('user_id'):
                    #     info_to_send.pop('user_id')
                    # if info_to_send.get('form_id'):
                    #     info_to_send.pop('form_id')

                    # dict_records_to_multi['update'].append(info_to_send)
                    # response_sistema = {'status_code': 0}
                    # proceso = ''
                    response_sistema = self.lkf_api.patch_record(info_to_send)
                    print("----- response actualizar registro:", response_sistema)
                    proceso = 'actualizados'
                else:
                    proceso = 'no_update'
                    response_sistema = {'status_code': 0}
            else:
                #print("***************** record to create", metadata)
                new_sets_in_row = {}
                for g, s in sets_in_row.items():
                    #s = sets_in_row[g]
                    len_recs = len( dict_records_copy['create'] )
                    dict_records_copy['create'].append(records[g])
                    new_sets_in_row[len_recs] = []
                    for dentro_grupo in s:
                        new_sets_in_row[len_recs].append( len( dict_records_copy['create'] ) )
                        dict_records_copy['create'].append(records[dentro_grupo])
                metadata.update({
                    'sets_in_row': new_sets_in_row
                })

                # Para SIGA se deben crear los registros uno por uno, se evita el post list
                if self.account_id == 17860:
                    response_sistema = self.lkf_api.post_forms_answers(metadata)
                    print("----- response crear registro:", response_sistema)
                    proceso = 'creados'
                else:
                    dict_records_to_multi['create'].append(metadata)
                    response_sistema = {'status_code': 0}
                    proceso = ''

            if response_sistema.get('status_code') > 300:
                proceso = 'error'
                msg_error_sistema = self.arregla_msg_error_sistema(response_sistema)
                for g in sets_in_row:
                    s = sets_in_row[g]
                    error_records.append(records[g]+[msg_error_sistema,])
                    for dentro_grupo in s:
                        error_records.append(records[dentro_grupo]+['',])
        return proceso

    def get_repeated_ids_in_filter(self, filters_catalog):
        dict_counts = {}
        for ff in filters_catalog:
            kk = list(ff.keys())[0]
            if not dict_counts.get(kk):
                dict_counts[kk] = 0
            dict_counts[kk] += 1
        return [ ii for ii in dict_counts if dict_counts[ii] > 1 ]

    def carga_doctos(self, form_id_to_load=None, read_excel_from=None):
        if self.record_id:
            self.update_status_record('procesando')
        global error_records
        error_records = []
        #try:
        if True:
            """
            Obtengo los renglones y las cabeceras del excel
            """
            if not self.current_record:
                self.current_record = {'folio': 'ApiLKF', 'answers': {}}
                print('**** leyendo el archivo Excel =',read_excel_from)
                header, records = self.upfile.read_file(file_name=read_excel_from)
            else:
                answer_file = self.answers[self.field_id_xls]
                file_url = answer_file[0]['file_url'] if type(answer_file) == list else answer_file['file_url']
                print('********************** file_url=',file_url)
                header, records = self.upfile.read_file(file_url=file_url)

            print('header', header)
            print('records', records[0])
            """
            Obtengo la información de la forma seleccionada del catálogo
            """
            print('self.answers', simplejson.dumps(self.answers, indent=3))
            print('self.form_id_to_load', form_id_to_load)
            print('self.form_id_to_load', form_id_to_load)
            print('self.field_id_catalog_form', self.field_id_catalog_form)
            print('self.field_id_catalog_form_detail', self.field_id_catalog_form_detail)
            if not form_id_to_load:
                field_forma = self.answers.get(self.field_id_catalog_form, {})
                ids_forma = field_forma.get(self.field_id_catalog_form_detail) or []
                if not ids_forma:
                    return self.update_status_record('error', msg_comentarios=
                        'La forma seleccionada en el catalogo (%s) no tiene un id de forma asociado. Revisa el registro en el catalogo de items.' % (field_forma,))
                id_forma_seleccionada = ids_forma[0]
            else:
                id_forma_seleccionada = form_id_to_load
            form_fields = self.lkf_api.get_form_id_fields(id_forma_seleccionada)
            # print('field_forma=',field_forma)
            # print('form_fields=',form_fields)
            if not form_fields:
                return self.update_status_record( 'error', msg_comentarios='No se encontró la forma %s'%(str(id_forma_seleccionada)))
            else:
                fields = form_fields[0]['fields']
                #print("+++++ fields:",fields)
                # Obtengo solo los índices que necesito de cada campo
                info_fields = [{k:n[k] for k in ('label','field_type','field_id','groups_fields','group','options','catalog_fields','catalog','default_value') if k in n} for n in fields]
                #print("+++++ info_fields:",info_fields)
                # Obtengo dentro de las opciones avanzadas si el registro necesita un Folio o es automatico
                advanced_options = form_fields[0]['advanced_options']
                folio_manual = advanced_options.get('folio',{}).get('manual',False)
            """
            Empiezo a trabajar la carga de los documentos
            """
            # procesando el archivo zip de carga
            if self.current_record.get('answers',{}).get(self.field_id_zip,{}):
                print('lllllllllllllleva zip')
                print(self.current_record['answers'])
                nueva_ruta, archivo_zip, file = self.procesa_zip(self.current_record, self.record_id)
                files_dir = os.listdir(nueva_ruta)
            else:
                nueva_ruta = ''
                files_dir = []
            #print("+++ files_dir:",files_dir)
            # header_dict contiene un diccionario con las cabeceras del xls y su posición, por ejemplo {cabecera1: 0}, los espacios se reemplazan por _
            header_dict = self.make_header_dict(header)
            #print("------- header_dict=",header_dict)
            # Valido que si el folio es manual venga una columna Folio en la primera columna del excel
            if folio_manual and (not header_dict.get('folio') or header_dict['folio'] > 0):
                return self.update_status_record('error', msg_comentarios='La forma tiene configurado el Folio manual y el archivo de carga no cuenta con la columna Folio')
            # Si el archivo de carga trae en la primera columna el campo "Folio" obtengo la lista y consulto si existen registros con ese folio en la forma correspondiente
            existing_records = {}
            if header_dict.get('folio') and header_dict['folio'] == 0:
                folios = [self.strip_special_characters(rec[0]) for rec in records if rec[0]]
                existing_records = self.get_records_existentes(id_forma_seleccionada, folios)
                #print("---------- existing_records:",existing_records)
            #print("++++ header_dict:",header_dict)
            # pos_field_dict contiene un diccionario con la posición del campo dentro de los registros del excel
            pos_field_dict = {header_dict[f['label'].lower().replace(' ','_')]:f for f in info_fields
                if f['label'].lower() != 'folio'
                and f['field_type'] not in ('catalog','catalog-select','catalog-detail')
                and f['label'].lower().replace(' ','_') in header_dict.keys()}
            #print 'pos_field_dict=',pos_field_dict

            ids_fields_no_update = [f['field_id'] for f in info_fields if f.get('label', '').lower().replace(' ','_') in self.fields_no_update]
            #print 'ids_fields_no_update=',ids_fields_no_update
            if header_dict.get('folio__enCampo'):
                pos_field_dict.update({header_dict['folio__enCampo']:f for f in info_fields if f['label'].lower() == 'folio' and not f['group']})
            #print("++++ pos_field_dict:",pos_field_dict)
            # Verifico si la carga tiene algún campo que sea de tipo Documento o Imagen
            fields_files = [pos_field_dict[p] for p in pos_field_dict if pos_field_dict[p]['field_type'] in ('file','images')]
            #print("++++ fields_files:",fields_files)
            # Obtengo un diccionario de los campos que son de tipo Catálogo
            dict_catalogs = {f['field_id']:f for f in info_fields if f['field_type']=='catalog'}
            dict_grupos = {f['field_id']:f['label'].lower().replace(' ','_') for f in info_fields if f['groups_fields']}
            #print("+++++ dict_grupos:",dict_grupos)
            #print("+++++ dict_catalogs:",dict_catalogs)
            for idc in dict_catalogs:
                ccat = dict_catalogs[idc]
                filters = ccat.get('catalog',{}).get('filters','')
                if filters:
                    info_catalog = self.lkf_api.get_catalog_id_fields(ccat.get('catalog',{}).get('catalog_id',0))
                    dict_filters = info_catalog.get('catalog',{}).get('filters',{})
                    #print('+++++ dict_filters',dict_filters)
                    ccat['catalog']['filters'] = dict_filters.get(filters, {})

                    # Reviso si hay campos repetidos en el filtro para entonces armar los $or
                    if dict_filters.get(filters):
                        list_repeated_fields = self.get_repeated_ids_in_filter(dict_filters.get(filters, {}).get('$and', []))
                        if list_repeated_fields:
                            print('list_repeated_fields =====',list_repeated_fields)
                            new_and = []
                            fields_or = {}
                            #dict_filters[filters]['$and'].append({'6205f73281bb36a6f1500000': {'$eq': 'Test01'}})
                            for rr in dict_filters.get(filters, {}).get('$and', []):
                                rr_idfield = list(rr.keys())[0]
                                if rr_idfield in list_repeated_fields:
                                    if not fields_or.get(rr_idfield):
                                        fields_or[rr_idfield] = {'$or': []}
                                    fields_or[rr_idfield]['$or'].append(rr[rr_idfield])
                                else:
                                    new_and.append(rr)
                            print('........... fields_or=',fields_or)
                            for fff in fields_or:
                                new_and.append({fff: fields_or[fff]})
                            print('........... new_and=',new_and)
                            ccat['catalog']['filters'] = {'$and':new_and}
            #print("----- dict_catalogs con filtro:", dict_catalogs)
            # Reviso si existen grupos repetitivos en el archivo de carga
            fields_groups = { f['field_id']: f['label'] for f in info_fields if f['field_type'] == 'group' }
            fields_for_sets = {}
            fields_for_catalog = {}

            dict_group_catalogs_inside = {}
            for f in info_fields:
                if f.get('group', False):
                    g_id = f['group']['group_id']
                    if f['field_type'] == 'catalog':
                        if not dict_group_catalogs_inside.get(g_id):
                            dict_group_catalogs_inside[g_id] = {}
                        if not dict_group_catalogs_inside[g_id].get( f['field_id'] ):
                            dict_group_catalogs_inside[g_id][ f['field_id'] ] = []
                    elif f['field_type'] == 'catalog-select':
                        dict_group_catalogs_inside[g_id][ f['catalog']['catalog_field_id'] ].append( f['label'] )
                    else:
                        if not fields_for_sets.get(g_id, False):
                            fields_for_sets[g_id] = []
                        fields_for_sets[g_id].append(f['label'])
                if f['field_type'] == 'catalog-select' and f.get('catalog', False):
                    c_id = f['catalog']['catalog_field_id']
                    if not fields_for_catalog.get(c_id, False):
                        fields_for_catalog[c_id] = []
                    fields_for_catalog[c_id].append(f['label'])

            list_groups = []
            for _g_id in dict_group_catalogs_inside:
                if not fields_for_sets.get(_g_id):
                    fields_for_sets[_g_id] = []
                for _c_id in dict_group_catalogs_inside[_g_id]:
                    _label_catalog = dict_catalogs[_c_id]['label']
                    for _label_select in dict_group_catalogs_inside[_g_id][_c_id]:
                        fields_for_sets[_g_id].append( '{}: {}'.format( _label_catalog, _label_select ) )
            print('+++++++++++++++++++++++ dict_group_catalogs_inside=',simplejson.dumps(dict_group_catalogs_inside,indent=4))
            print('++++ fields_for_sets=',fields_for_sets)
            print('++++ fields_for_catalog=',fields_for_catalog)
            for g in fields_groups:
                for s in fields_for_sets.get(g, []):
                    list_groups.append(u'{}:_{}'.format(fields_groups[g].lower().replace(' ', '_'), s.lower().replace(' ', '_')))
            list_catalogs = []
            for c in dict_catalogs:
                for d in fields_for_catalog.get(c, []):
                    list_catalogs.append(u'{}:_{}'.format(dict_catalogs[c]['label'].lower().replace(' ', '_'), d.lower().replace(' ', '_')))
            print('list_groups=',list_groups)
            print('list_catalogs=',list_catalogs)

            grupos_en_excel = {h:header_dict[h] for h in header_dict if h in list_groups}
            print('++++ grupos_en_excel', grupos_en_excel)
            #catalogs_en_excel = {h:header_dict[h] for h in header_dict if h in list_catalogs}
            catalogs_en_excel = {}
            for h in header_dict:
                pos_h = header_dict[h]
                if ':_' in h:
                    if h in list_catalogs:
                        catalogs_en_excel.update({ h: pos_h })
                    else:
                        list_h = h.split(':_')
                        if len(list_h) == 3:
                            to_eval_in_group = list_h[0] + ':_' + list_h[2]
                            if to_eval_in_group in list_groups:
                                catalogs_en_excel.update({
                                    '{}:_{}'.format(list_h[1], list_h[2]): pos_h
                                })
            print('++++ catalogs_en_excel', catalogs_en_excel)
            grupos_en_excel.update( catalogs_en_excel )
            if grupos_en_excel:
                pos_field_dict_grupos = {}
                for grupo_campo in grupos_en_excel:
                    pos = grupos_en_excel[grupo_campo]
                    list_grupos = grupo_campo.split(":_")
                    label_campo = list_grupos[len(list_grupos)-1]
                    #pos_field_dict_grupos.update( {pos:f for f in info_fields if label_campo == f['label'].lower().replace(' ','_') and (f['group'] or f['field_type']=='catalog-select')} )
                    for f in info_fields:
                        f_label = f['label'].lower().replace(' ','_')
                        if f['field_type']=='catalog-select':# and label_campo == f_label:
                            label_catalog = dict_catalogs[f['catalog']['catalog_field_id']]['label'].lower().replace(' ','_')
                            if (label_catalog+':_'+f_label) in grupo_campo:
                                pos_field_dict_grupos.update({pos:f})
                        if f['group']:
                            label_grupo = dict_grupos[f['group']['group_id']]
                            if grupo_campo == label_grupo+':_'+f_label:
                                pos_field_dict_grupos.update({pos:f})
                pos_field_dict.update(pos_field_dict_grupos)
            #print("------ pos_field_dict:",pos_field_dict)
            # Creo una lista con las posiciones de los campos que no son Grupos, me servirá para crear o aun no el registro
            not_groups = [header_dict[h] for h in header_dict if h not in list_groups and h != 'folio']
            print("++++ not_groups",not_groups)
            # Metadatos de la forma donde se creará el registro
            metadata_form = self.lkf_api.get_metadata(form_id=id_forma_seleccionada )
            # Necesito un diccionario que agrupe los registros que se crearán y los que están en un grupo repetitivo y pertenecen a uno principal
            group_records = {i:[] for i,r in enumerate(records) if [r[j] for j in not_groups if r[j]]}
            grupo = None
            for i, r in enumerate(records):
                if grupo == None:
                    continue
                if [r[j] for j in not_groups if r[j]]:
                    grupo = i
                else:
                    group_records[grupo].append(i)
            print("++++ group_records",group_records)
            # Obtengo una lista de campos que son de tipo file o images
            file_records = [i for i in pos_field_dict if pos_field_dict[i]['field_type'] in ('file','images', 'files')]
            print("++++ file_records",file_records)
            # Agrego información de la carga
            metadata_form.update({'properties': {"device_properties":{"system": "SCRIPT","process":"Carga Universal", "accion":'CREA Y ACTUALIZA REGISTROS DE CUALQUIER FORMA', "folio carga":self.current_record['folio'], "archive":"carga_documentos_a_forma.py"}}})
            print("***** Empezando con la carga de documentos *****")
            resultado = {'creados':0,'error':0,'actualizados':0, 'no_update':0}
            answers = {}
            total_rows = len(records)
            subgrupo_errors = []
            dict_records_to_multi = {'create': [], 'update': []}
            dict_records_copy = {'create': [], 'update': {}}
            list_cols_for_upload = list( pos_field_dict.keys() )
            print('list_cols_for_upload =',list_cols_for_upload)
            metadata = None
            for p, record in enumerate(records):
                print("=========================================== >> Procesando renglon:",p)
                if p in subgrupo_errors:
                    error_records.append(record+['',])
                    continue
                # Recorro la lista de campos de tipo documento para determinar si el contenido en esa posición está dentro del zip de carga
                no_en_zip = [record[i] for i in file_records if record[i] and record[i] not in files_dir]
                # print("------ no_en_zip:", no_en_zip)
                new_record = [record[i] for i in not_groups if record[i] and i in list_cols_for_upload]
                if new_record and p != 0:
                    if metadata.get('answers',{}):
                        proceso = self.crea_actualiza_record(metadata, existing_records, error_records, records, sets_in_row, dict_records_to_multi, dict_records_copy, ids_fields_no_update)
                        if proceso:
                            resultado[proceso] += 1
                    answers = {}
                if new_record:
                    sets_in_row = {p: group_records[p]}
                if no_en_zip:
                    docs_no_found = ''
                    docs_no_found += ', '.join([str(a) for a in no_en_zip if a])
                    error_records.append(record+['Los documentos %s no se encontraron en el Zip'%(docs_no_found),])
                    resultado['error'] += 1
                    if new_record:
                        subgrupo_errors = group_records[p]
                        metadata = metadata_form.copy()
                        metadata.update({'answers': {}})
                    continue
                answers = self.procesa_row(pos_field_dict, record, files_dir, nueva_ruta, id_forma_seleccionada, answers, p, dict_catalogs)
                if new_record:
                    if folio_manual and not record[0]:
                        error_records.append(record+['La forma tiene configurado el folio manual por lo que el registro requiere un número de Folio'])
                        resultado['error'] += 1
                        subgrupo_errors = group_records[p]
                        continue
                    metadata = metadata_form.copy()
                    metadata.update({'answers': answers})
                    if folio_manual or (header_dict.get('folio') and header_dict['folio'] == 0):
                        metadata.update({'folio':str(record[0])})
                if p == total_rows-1:
                    if metadata == None:
                        metadata = metadata_form.copy()
                        metadata.update({'answers': answers})
                        sets_in_row = {
                            0: list(group_records.keys())
                        }
                    proceso = self.crea_actualiza_record(metadata, existing_records, error_records, records, sets_in_row, dict_records_to_multi, dict_records_copy, ids_fields_no_update)
                    if proceso:
                        resultado[proceso] += 1
            print('***************dict_records_to_multi update=',dict_records_to_multi['update'])
            #print('***************dict_records_copy=',dict_records_copy)
            #dict_sets_in_row = {}
            if dict_records_to_multi['create']:
                dict_sets_in_row = {x: list_create['sets_in_row'] for x, list_create in enumerate(dict_records_to_multi['create'])}
                response_multi_post = self.lkf_api.post_forms_answers_list(dict_records_to_multi['create'])
                print('===== response_multi_post:', response_multi_post)
                for x, dict_res in enumerate(response_multi_post):
                    sets_in_row = dict_sets_in_row[x]
                    res_status = dict_res.get('status_code', 300)
                    if res_status < 300:
                        resultado['creados'] += 1
                    else:
                        resultado['error'] += 1
                        msg_error_sistema = self.arregla_msg_error_sistema(dict_res)
                        for g in sets_in_row:
                            s = sets_in_row[g]
                            error_records.append(dict_records_copy['create'][g]+[msg_error_sistema,])
                            for dentro_grupo in s:
                                error_records.append(dict_records_copy['create'][dentro_grupo]+['',])
            if dict_records_to_multi['update']:
                #dict_sets_in_row = {x: list_create['sets_in_row'] for x, list_create in enumerate(dict_records_to_multi['update'])}
                response_bulk_patch = self.lkf_api.bulk_patch(dict_records_to_multi['update'], id_forma_seleccionada, threading=True)
                print('===== response_bulk_patch=',response_bulk_patch)
                for f in response_bulk_patch:
                    dict_res = response_bulk_patch[ f ]
                    sets_in_row = dict_records_copy['update'][f]
                    res_status = dict_res.get('status_code', 300)
                    if res_status < 300:
                        resultado['actualizados'] += 1
                    else:
                        resultado['error'] += 1
                        msg_error_sistema = self.arregla_msg_error_sistema(dict_res)
                        for g in sets_in_row:
                            s = sets_in_row[g]
                            error_records.append(records[g]+[msg_error_sistema,])
                            for dentro_grupo in s:
                                error_records.append(records[dentro_grupo]+['',])
            try:
                if files_dir:
                    # Elimino todos los archivos después de que ya los procesé
                    for file_cargado in files_dir:
                        os.remove(os.path.join(nueva_ruta, file_cargado))
                    #os.remove(nueva_ruta+file)
                    shutil.rmtree(nueva_ruta)
            except Exception as e:
                print("********************* exception borrado",e)
                return False
            if not resultado['error']:
                if self.current_record['answers'].get(self.field_id_error_records):
                    sin_file_error = self.current_record['answers'].pop(self.field_id_error_records)
                if not resultado['creados'] and not resultado['actualizados']:
                    return self.update_status_record('error', msg_comentarios='Registros Creados: %s, Actualizados: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['no_update'])))
                else:
                    return self.update_status_record( 'carga_terminada', msg_comentarios='Registros Creados: %s, Actualizados: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['no_update'])))
            else:
                if error_records:
                    if self.record_id:
                        self.current_record['answers'].update( self.lkf_api.make_excel_file(header + ['error',], error_records, self.current_record['form_id'], self.field_id_error_records) )
                    else:
                        error_file = self.lkf_api.make_excel_file(header + ['error',], error_records, None, self.field_id_error_records, is_tmp=True)
                        dict_respuesta = {
                            'error': 'Registros Creados: {}, Actualizados: {}, Erroneos: {}, No actualizados por información igual: {}'.format( resultado['creados'], resultado['actualizados'], resultado['error'], resultado['no_update'] )
                        }
                        dict_respuesta.update(error_file)
                        return dict_respuesta
                return self.update_status_record( 'error', msg_comentarios='Registros Creados: %s, Actualizados: %s, Erroneos: %s, No actualizados por información igual: %s'%(str(resultado['creados']), str(resultado['actualizados']), str(resultado['error']), str(resultado['no_update'])))
            return True
        # except Exception as e:
        #     print("------------------- error:",e)
        #     return self.update_status_record(current_record, record_id, 'error', msg_comentarios='Ocurrió un error inesperado, favor de contactar a soporte')


class Schedule(Base):


    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):


        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)

        self.mf.update({
            'fecha_primer_evento':'abcde0001000000000010001',
            'dag_id': 'abcde0001000000000000000'
            }
            )

        print('shcedlue mf' , self.mf)

        self.PROGRAMAR_TAREAS = self.lkm.form_id('programar_tareas', 'id')

        self.f.update({
        })

    def calc_date_as_function(self, first_date, tz_offset, timeframe =None, timeframe_unit=None):
        #TODO calcular funcion para que airflow calucle el tiempo
        #ejemplo calc_date('$today', 1 , 'mes')
        #
        '''
        Como por defult se correo en UTC+0, se toma en cuenta que la fecha incio de la tarea.
        OJO esta no es la fehca cuando se ejecuta procesa si no la fecha compromiso q ve el usuario
        se adelante al huzo horario, como en se va a correr con un {% today %} se tiene q agrear 5 horas
        '''
        time_offset = '1970-01-01 00:00:00'
        if tz_offset >= 0:
            operator = '+'
        else:
            operator = '-'
        time_offset = self.calc_date(time_offset , tz_offset , 'minutes', operator)
        if timeframe and timeframe_unit:
            time_offset = self.calc_date(time_offset , timeframe , timeframe_unit)
        due_epoch = datetime.datetime.strptime(time_offset, '%Y-%m-%d %H:%M:%S')
        seconds = int(due_epoch.strftime('%s'))
        hours = int(seconds / 3600)
        #TODO que funcione en bloques de minutos, actualmente solo funciona
        # en horas debido al int(second/3600) por lo tanto no soporta un 1.5 o .5
        if hours >= 0 :
          first_date = '{% ' + ' $today + $hours + {}'.format(abs(hours)) + ' %}'
        else:
          first_date = '{% ' + ' $today + $hours - {}'.format(abs(hours)) + ' %}'
        return first_date

    def calc_date(self, first_date, timeframe, timeframe_unit, operator='+'):
        '''
        Recibe una fecha como string y suma o resta segun sea configurado
        Regresa una fecha

        '''
        if first_date.find('$') >= 0:
            first_date = calc_funcint(first_date, return_hour=True)
        due_date = ''
        # first_date = '2024-01-01 00:00:00'
        first_date_dt = datetime.datetime.strptime(first_date, '%Y-%m-%d %H:%M:%S')
        if timeframe < 0 and operator == '+':
            operator = '-'
        elif timeframe < 0 and operator == '-':
            operator = '+'
        if timeframe_unit in ('segundos', 'seconds', 'sec'):
            if operator == '-':
                due_date = first_date_dt - timedelta(seconds=timeframe)
            else:
                due_date = first_date_dt + timedelta(minutes=timeframe)
        if timeframe_unit in ('minutos', 'minutes', 'min'):
            if operator == '-':
                due_date = first_date_dt - timedelta(minutes=timeframe)
            else:
                due_date = first_date_dt + timedelta(minutes=timeframe)
        if timeframe_unit in ('horas', 'hours', 'hr'):
            if operator == '-':
                due_date = first_date_dt - timedelta(hours=timeframe)
            else:
                due_date = first_date_dt + timedelta(hours=timeframe)
        if timeframe_unit in ('dias', 'days', 'dy'):
            if operator == '-':
                due_date = first_date_dt - timedelta(days=timeframe)
            else:
                due_date = first_date_dt + timedelta(days=timeframe)
        if timeframe_unit in ('semanas', 'weeks', 'wk'):
            if operator == '-':
                due_date = first_date_dt - timedelta(weeks=timeframe)
            else:
                due_date = first_date_dt + timedelta(weeks=timeframe)
        if timeframe_unit in ('mes', 'month', 'mth'):
            if operator == '-':
                next_month = first_date_dt.month - 1
                year = first_date_dt.year
                day = first_date_dt.day
                if next_month == 0:
                    next_month = 12
                    year -= 1
            else:
                next_month = first_date_dt.month +1
                year = first_date_dt.year
                day = first_date_dt.day
                if next_month == 13:
                    next_month = 1
                    year += 1
            due_date = '{}-{}-{} {}'.format(year, next_month, day , first_date[-8:])
            due_date =  datetime.strptime(due_date, '%Y-%m-%d %H:%M:%S')
            if operator == '-':
                due_date = due_date + timedelta(days=1)
            else:
                due_date = due_date - timedelta(days=1)
        return due_date.strftime('%Y-%m-%d %H:%M:%S')

    def convert_usr_id_to_dict(self, user_ids):
        user_info = []
        for user_id in user_ids:
            user_data = self.lkf_api.get_user_by_id(user_id)
            if user_data:
                user_info.append({
                    'account_id': user_data.get('parent_info',{}).get('id'),
                    'user_id': user_id,
                    'name': user_data.get('name'),
                    'username': user_data.get('email'),
                    'email': user_data.get('email'),
                    'resource_kind': 'user',
                    })
        return user_info

    def delete_cron(self, item_id=None, folio=None, cron_id=None):
        if not cron_id:
            current_record = self.get_record_from_db( item_id, folio )
            answers = current_record.get('answers')
            cron_id = answers.get(self.mf['dag_id'])
            if not cron_id:
                msg_error_app = {
                    "error":{"msg": ["No CronId found on folio {}!!".format(folio)],
                        "label": "Cron Id",
                        "error":["No CronId found on folio {}!!".format(folio)]},
                }
                return msg_error_app
        res = self.lkf_api.delete_cron(cron_id)
        res.update({'deleted': True})
        return res

    def get_answers_map(self, task, description, first_date, due_date, status, field_map, group_field_map ):
        answers = {}
        if task:
            answers.update({'abcde0001000000000000006':task})
        if description:
            answers.update({'abcde0001000000000000007':description})
        if first_date:
            answers.update({'fffff0001000000000000001':first_date})
        if due_date:
            answers.update({'fffff0001000000000000002':due_date})
        if status:
            answers.update({'abcde0001000000000000020':status.lower().replace(' ', '_')})
        group_answers = group_field_map.get('abcde0001000000000000008',[])
        group_field_ans_map = []
        field_ans_map = {}
        for ans in group_answers:
            question = ans.get('abcde0001000000000000009')
            try:
                is_field = ObjectId(question)
                field_type = ans.get('abcde0001000000000000010')
                if 'contestar_respuesta' in field_type:
                    print('es un Respuesta')
                    field_ans_map[question] = ans.get('abcde0001000000000000011')

                if 'subir/descargar_imagen' in field_type:
                    print('es un Imagen')
                    field_ans_map[question] = ans.get('abcde0001000000000000014')

                if 'subir/descargar_documento' in field_type:
                    print('es un documento')
                    field_ans_map[question] = ans.get('abcde0001000000000000013')

                if 'ingresar_cantidad' in field_type:
                    print('es un Cantidad')
                    field_ans_map[question] = float(ans.get('abcde0001000000000000011'))

                if 'ingresar_fecha' in field_type:
                    print('es un Fecha')
                    field_ans_map[question] = ans.get('abcde0001000000000000012')

            except errors.InvalidId:
                is_field = False
                group_field_ans_map.append(ans)
        if field_ans_map:
            answers.update(field_ans_map)
        if group_field_ans_map:
            answers.update({'abcde0001000000000000008':group_field_ans_map})
        return answers

    def get_dag_dates(self, data):
        res = {}
        dag_info = self.unlist(data.get('dag_info',{}))
        next_run = dag_info.get('next_dagrun')
        create_after = dag_info.get('next_dagrun_create_after')
        if next_run and create_after:
            res ={
                'abcde000100000000000f000': self.lkf_date(next_run),
                'abcde000100000000000f001': self.lkf_date(create_after),
            }
        return res

    def get_form_fileshare(self, item_id):
        shared_users = self.lkf_api.get_form_users(item_id)
        user_ids = [user['id'] for user in shared_users if user.get('id')]
        return user_ids

    def get_record_from_db(self, item_id, folio):
        query = {
            'item_id': item_id,
            'folio': folio,
            'deleted_at': {'$exists': False}
        }
        select_columns = {'folio':1,'user_id':1,'item_id':1,'answers':1,'_id':1,'connection_id':1,'created_at':1,'other_versions':1,'timezone':1}
        record_found = self.cr.find(query, select_columns)
        print('query', query)
        return record_found.next()

    def get_schedule_config(self, answers):
        is_recurrent = answers.get('abcde0001000000000010006')
        repeat_every = answers.get('abcde0001000000000010007')
        happens_every = answers.get('abcde0001000000000010009')
        first_date = answers.get(self.mf['fecha_primer_evento'])
        f_date = datetime.datetime.strptime(first_date, '%Y-%m-%d %H:%M:%S')

        minute = answers.get('abcde0001000000000010010', f_date.minute)
        repeats_every_xminute = answers.get('abcde0001000000000010011')
        hour = answers.get('abcde0001000000000010012', f_date.hour)
        repeats_every_xhour = answers.get('abcde0001000000000010013')

        week_day = answers.get('abcde0001000000000010014', f_date.weekday)
        week = answers.get('abcde0001000000000010015')
        day_of_month = answers.get('abcde0001000000000010016', f_date.day)
        repeats_eveyr_xday = answers.get('abcde0001000000000010017')
        on_month = answers.get('abcde0001000000000010018', f_date.month)
        repeats_eveyr_xmonth = answers.get('abcde0001000000000010019')

        frecuency = {}
        if is_recurrent == 'cuenta_con_una_recurrencia':

            if repeat_every == 'configurable':
                if 'minuto' in happens_every and minute >= 0:
                    frecuency['every_minute'] = minute
                    if repeats_every_xminute:
                        frecuency['every_other_minute'] = repeats_every_xminute

                if 'hora' in happens_every and hour >= 0:
                    frecuency['every_hour'] = hour
                    if repeats_every_xhour:
                        frecuency['every_other_hour'] = repeats_every_xhour

                if 'dia_de_la_semana' in happens_every:
                    frecuency['every_week_day'] = []
                    if 'domingo' in week_day:
                        frecuency['every_week_day'].append('sunday')
                    if 'lunes' in week_day:
                        frecuency['every_week_day'].append('monday')
                    if 'martes' in week_day:
                        frecuency['every_week_day'].append('tuesday')
                    if 'miercoles' in week_day:
                        frecuency['every_week_day'].append('wednesday')
                    if 'jueves' in week_day:
                        frecuency['every_week_day'].append('thursday')
                    if 'viernes' in week_day:
                        frecuency['every_week_day'].append('friday')
                    if 'sabado' in week_day:
                        frecuency['every_week_day'].append('saturday')
                    if week:
                        if week == 'primer_semana_del_mes':
                            frecuency['week_number'] = 1
                        if week == 'segunda_semana_del_mes':
                            frecuency['week_number'] = 2
                        if week == 'tercera_semana_del_mes':
                            frecuency['week_number'] = 3
                        if week == 'cuarta_semana_del_mes':
                            frecuency['week_number'] = 4
                        if week == 'quinta_semana_del_mes':
                            frecuency['week_number'] = 5
                    if not frecuency['every_week_day']:
                        frecuency.pop('every_week_day')
                if 'dia_del_mes' in happens_every and day_of_month:
                    frecuency['every_day'] = day_of_month
                    if repeats_eveyr_xday:
                        frecuency['every_other_day'] = repeats_eveyr_xday

                if 'mes' in happens_every:
                    if on_month:
                        if isinstance(on_month, list):
                            frecuency['every_month'] = [month_dict[month] for month in on_month]
                        else:
                            frecuency['every_month'] = month_dict[on_month]
                    else:
                        month = datetime.strptime(first_date, '%Y-%m-%d %H:%M:%S').month
                        frecuency['every_month'] = month
                    if repeats_eveyr_xmonth:
                        frecuency['every_other_month'] = repeats_eveyr_xmonth
            else:
                if repeat_every == 'hora':
                    frecuency['hourly'] = True
                elif repeat_every == 'diario':
                    frecuency['daily'] = True
                elif repeat_every == 'semana':
                    frecuency['weekly'] = True
                elif repeat_every == 'mes':
                    frecuency['monthly'] = True
                elif repeat_every == 'año':
                    frecuency['yearly'] = True
                at_beginning = answers.get('abcde0001000000000010008')
                if at_beginning == 'a_principio_del_periodo':
                    frecuency['at_beginning'] = True
        else:
            frecuency['once'] = True
        return frecuency

    #Grupo "Parametros del Script" de la forma Programar Tareas
    SCRIPT_PARAMS_GROUP = 'abcde0001000000000030001'
    SCRIPT_PARAM_NAME = 'abcde0001000000000030002'
    SCRIPT_PARAM_VALUE = 'abcde0001000000000030003'

    def parse_script_param(self, value):
        """
        Los parametros se capturan como texto en la forma, aqui se convierten al tipo
        real para que lleguen al DAG como numero, booleano, lista o diccionario:
            '2'                       -> 2
            '2.5'                     -> 2.5
            'si'                      -> True
            '{"Rondin Nocturno": 2}'  -> {'Rondin Nocturno': 2}
            'programado'              -> 'programado'
        """
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            return value
        if value.lower() in ('true', 'si', 'sí'):
            return True
        if value.lower() in ('false', 'no'):
            return False
        try:
            return simplejson.loads(value)
        except ValueError:
            return value

    def get_script_map(self):
        """
        Parametros extra que se le mandan al script cuando el item programado es un
        script (LKFRunScript).

        Se capturan en el grupo "Parametros del Script" de la forma Programar Tareas,
        un renglon por parametro (Parametro / Valor), y se agregan al params de la
        tarea del DAG de airflow junto con el script_id:

            params = {'script_id': 163256, 'horas': 2}

        De ahi LKFRunScript los manda en el post de run_script y el script los lee.
        Ej. para Cerrar Rondines: horas=2, minutos_sin_check=15,
        horas_por_recorrido={"Rondin Nocturno": 2, "Planta Norte::Rondin Perimetral": 5}
        """
        params = {}
        for row in self.answers.get(self.SCRIPT_PARAMS_GROUP, []) or []:
            if not isinstance(row, dict):
                continue
            name = self.unlist(row.get(self.SCRIPT_PARAM_NAME))
            if not name:
                continue
            value = self.parse_script_param(self.unlist(row.get(self.SCRIPT_PARAM_VALUE)))
            params[str(name).strip()] = value
        if params:
            print('======log: parametros del script:', params)
        return params

    def lkf_date(self, date_str):
        global current_record
        tz_offset = self.current_record.get('tz_offset', -300)
        print('tz_offset', tz_offset)
        lkf_date = datetime.datetime.strptime(date_str[:19], '%Y-%m-%dT%H:%M:%S') + timedelta(minutes=tz_offset)
        print('lkf_date', lkf_date)
        lkf_date = lkf_date.strftime('%Y-%m-%d %H:%M:%S')
        return lkf_date

    def schedule_task(self):
        '''
        start_date: es la fecha con la que se va a porgramar la recurrencia del dag
        ojo si esta fecha aun no pasa, las tareas del dag sencillamente no corren
        por default el start date es igual a la fecha de la primer ejecucion, a menos de que se
        programe con anticipacion.
        '''
        response = {}
        #TODO obtener el huzo horario del usuario y calcular us tzoffset
        tz_offset = self.current_record.get('tz_offset', -300)
        dag_id = self.answers.get(self.mf['dag_id'])
        action = self.answers.get('abcde00010000000a0000001')
        if not self.answers or  action in ('eliminar', 'delete'):
            if dag_id:
                return self.delete_cron(cron_id = dag_id)
            else:
                return self.delete_cron(self.current_record.get('item_id'), self.current_record.get('folio'))
        task_type = 'create_and_assign'
        if action in ('pausar', 'pause','pausa'):
            if not dag_id:
                msg_error_app = {
                    "error":{"msg": ["Cron ID is needed, only existing Crons can be paused!"], "label": "Cron Id", "error":["Cron ID is needed, only existing Crons can be paused!!!"]},
                }
                raise Exception(simplejson.dumps(msg_error_app))
            body = {
                'dag_id': dag_id,
                'is_paused': True
            }
            response = self.lkf_api.update_cron(body)
            if response.get('status_code') == 200:
                response['is_paused'] = True
            return response
        elif action in ('corriendo', 'running','programar','program') and dag_id:
            body = {
                'dag_id': dag_id,
                'is_pause': False
            }
            response = self.lkf_api.update_cron(body)
            if response.get('satus_code') == 200:
                response['is_paused'] = False


        first_date = self.answers.get(self.mf['fecha_primer_evento'])
        #por default se corre en UTC+0
        start_date = first_date
        anticipacion = self.answers.get('abcde0002000000000010001')
        timeframe_ant = self.answers.get('abcde0002000000000010004')
        timeframe_unit_ant = self.answers.get('abcde0002000000000010005','horas')
        if anticipacion == 'si':
            if timeframe_ant:
                start_date = self.calc_date(first_date, timeframe_ant, timeframe_unit_ant, operator='-')
                start_date = self.calc_date(start_date, tz_offset, 'minutes')
        # print('start date ', start_datestop)

        end_date = self.answers.get('abcde0001000000000010099')
        timeframe = self.answers.get('abcde0001000000000010004')
        timeframe_unit = self.answers.get('abcde0001000000000010005',1)
        #
        due_date = self.calc_date_as_function(first_date, tz_offset, timeframe, timeframe_unit)
        first_date = self.calc_date_as_function(first_date, tz_offset)

        task_name = self.answers.get('abcde0001000000000000001')

        task_st = self.answers.get('abcde0001000000000000006')
        duration = self.answers.get('abcde0001000000000000016',1) * 3600
        description = self.answers.get('abcde0001000000000000007')
        status = self.answers.get('abcde0001000000000000020')

        #cambia cada forma
        field_map = {'abcded001000000000000001': self.answers.get('abcded001000000000000001')}
        group_field_map = {'abcde0001000000000000008': self.answers.get('abcde0001000000000000008')}

        asigne_to = self.answers.get('abcde0001000000000020001',[])
        assigned_users = self.answers.get('abcde0001000000000020002',[])
        custom_cron = False


        # if repeat_every in ('custom', 'configurable'):
        #     custom_cron = answers.get('abcde0001000000000010020')
        #     if not custom_cron:
        #         error_msg = 'Si se indica una configuracion custom debe de poner un cron custom'
        # else:

        schedule_config = self.get_schedule_config(self.
            answers)
        if not schedule_config:
            error_msg = 'No se encontro configuracion'
        body = {}
        print('self.CATALOGO_FORMAS_CAT_OBJ_ID',self.CATALOGO_FORMAS_CAT_OBJ_ID)
        print('self.form_id',self.mf['form_id'])
        item_id = self.answers.get(self.CATALOGO_FORMAS_CAT_OBJ_ID,{}).get(self.mf['form_id'],[])[0]
        item_type = self.answers.get(self.CATALOGO_FORMAS_CAT_OBJ_ID,{}).get(self.mf['form_type'],[])[0]
        if not item_type or not item_id:
            msg_error_app = {
                "error":{"msg": ["Error al obtener el tipo de recurso (item)"], "label": "Cron Id", "error":["Error al obtener el tipo de recurso (item)"]},
            }
            raise Exception(simplejson.dumps(msg_error_app))
        if type(item_type) == list:
            item_type = item_type[0]
        item_type = item_type.lower()
        if item_type == 'script':
            task_type = 'LKFRunScript'
        if not item_id:
            error_msg = 'Es requerido tener una forma seleccionada'

        if dag_id:
            body['id'] = dag_id
        body['subscription_id'] = item_id
        body['subscription_type'] = item_type
        body['name'] = task_name
        body['description'] = description
        body['default_args'] = {
            "email":["josepato@linkaform.com","roman.lezama@linkaform.com"],
            "retries":1,
            "email_on_failure" : True,
            "retry_delay" : "timedelta(seconds=30)"
        }

        APIKEY = self.settings.config.get('APIKEY',self.settings.config.get('API_KEY'))
        body['params'] = {'api_key':APIKEY}
        #TODO calcular el first date , para que arrance la recurrencia tomando en cuenta
        # el tiempo de anticipacion
        body['dag_params'] = {
            "concurrency":3,
            "catchup": False,
            "duration": duration,
            "start_date":"datetime({} ,{}, {}, {}, {})".format(
                int(start_date[:4]),
                int(start_date[5:7]),
                int(start_date[8:10]),
                int(start_date[11:13]),
                int(start_date[14:16]),
                int(start_date[17:19]),
            )
        }

        if custom_cron:
            body['dag_params'].update({'schedule_interval':custom_cron})
        else:
            body['dag_params'].update({'schedule_config':schedule_config})

        if end_date:
            body['dag_params'].update({
                "end_date":"datetime({} ,{}, {}, {}, {})".format(
                int(end_date[:4]),
                int(end_date[5:7]),
                int(end_date[8:10]),
                int(end_date[11:13]),
                int(end_date[14:16]),
                int(end_date[17:19]),
                )
                })

        body['tasks'] = [{
            "name":"LKF Login",
            "operator_lib":"lkf_operator",
            "operator":"LKFLogin",
            "downstream_task_id":[]
        }]
        downstream_task_id = 1
        if task_type == 'create_and_assign':
            task = {
                "name":task_name,
                "operator_lib":"lkf_operator",
                "operator":"CreateAndAssignTask",
                "params":{
                    "form_id":item_id,
                    "answers":self.get_answers_map(task_st, description, first_date, due_date, status, field_map, group_field_map),
                }
            }
            #if 'todos_los_usuarios_que_tengan_el_formulario_ compartido' in asigne_to:
            body['tasks'].append(task)
            downstream_task_id += 1
            body['tasks'][0]['downstream_task_id'].append(downstream_task_id)
            all_user_ids = []
            assigne_2_group = []
            if 'todos_los_usuarios_que_tengan_el_formulario_compartido' in  asigne_to:
                fileshare_user_ids = self.get_form_fileshare(item_id)
                all_user_ids += self.convert_usr_id_to_dict(fileshare_user_ids)
            for gset in assigned_users:
                if gset.get(self.f['asignar_a']) == 'grupo':
                    udata = gset.get(self.GROUP_OBJ_ID,{})
                    group_id = self.unlist(udata.get(self.f['group_id']))
                    group_name = self.unlist(udata.get(self.f['group_name']))
                    # grp_set = set.get(GROUP_CATALOG_ID)
                    assigne_type = gset.get(self.f['asignar_de_grupo'])
                    if assigne_type == 'un_solo_registro':
                        assigne_2_group.append({'group_id':group_id, 'group_name':group_name})
                    else:
                        group_users = self.lkf_api.get_group_users(group_id)
                    # guser_id = [user['id'] for user in group_users if user.get('id')]
                    # user_idsG = update_users(user_ids, guser_id)
                        all_user_ids += self.update_users(all_user_ids, group_users)
                elif gset.get(self.f['asignar_a']) == 'usuario':
                    udata = gset.get(self.USUARIOS_OBJ_ID,{})
                    udata_name = udata.get('638a9a7767c332f5d459fc81')
                    udata_email = self.unlist(udata.get('638a9a7767c332f5d459fc82',[]))
                    udata_username = self.unlist(udata.get('638a9a7767c332f5d459fc82',[]))
                    udata_user_id = self.unlist(udata.get('638a9a99616398d2e392a9f5',[]))
                    data = {
                        "name": udata_name,
                        "email": udata_email,
                        "username": udata_username,
                        "user_id": udata_user_id,
                        "account_id":self.account_id,
                        "resource_kind":"user"
                    }
                    all_user_ids += self.update_users(all_user_ids, data)
            if all_user_ids:
                body['assign'] = {'assign_users':[]}
            elif assigne_2_group:
                body['assign'] = {'assign_group': assigne_2_group}

            for assige_usr in all_user_ids:
                # user_data = {
                #     "resource_kind":"user",
                #     "email":"user_email",
                #     "username":"usernameuser",
                #     "user_id":assige_usr,
                #     "account_id":9804}
                # this_task = deepcopy(task)
                # print('un user......', this_task)
                body['assign']['assign_users'].append(assige_usr)
                # this_task['params']['assinge_user_id'] = assige_usr.get('user_id')
                # body['tasks'].append(this_task)
                # downstream_task_id += 1
                # print('tasks',simplejson.dumps(body['tasks'], indent=4))
                # body['tasks'][0]['downstream_task_id'].append(downstream_task_id)
                # task['params'].update({'assinge_user_id':assige_usr})
                # th_body = deepcopy(body)
                # th_body['dag_params'].update({'dag_id_suffix': str(assige_usr)})
                # th_body['tasks'].append(task)
                # print('th_body=',th_body)

            #print('body=', body['dag_params'])
            response.update(self.subscribe_cron(body))
            # print('si nos regresa el res....', response)
        elif task_type == 'LKFRunScript':
            task = {
                "name":task_name,
                "operator_lib":"lkf_operator",
                "operator":task_type,
                "description":task_st,
                "summary":description,
                "params":{
                    "script_id":item_id,
                }
            }
            #TODO place the script parameters answers
            task["params"].update(self.get_script_map())
            body['tasks'].append(task)
            downstream_task_id += 1
            body['tasks'][0]['downstream_task_id'].append(downstream_task_id)
            response.update(self.subscribe_cron(body))
        return response

    def subscribe_cron(self, body):
        # print('sub=',body)
        subscribe = self.lkf_api.subscribe_cron(body)
        return subscribe
        #todo borrar regla
        #hacer coleccion para que el dag id sea el object id
        #la idea que el dag_name_id se el objectid es para que se pueda editar de
        #manera sencilla porque si el nombre se tiene que editar y el nombre
        #compuesto por parametros, los parametros no pueden cambiar
        #hay que conectar airflow bob con mongo

    def update_users(self, all_users, new_users):
        ids = []
        for x in all_users:
            if not x.get('user_id'):
                x['user_id'] = x['id']
            ids.append(x['user_id'])
        if type(new_users) == dict:
            new_users = [new_users,]
        for x in new_users:
            if x.get('id') and x.get('id') not in ids:
                x['user_id'] = x['id']
                all_users.append(x)
            elif x.get('user_id') and x.get('user_id') not in ids :
                all_users.append(x)

        return all_users
