# -*- coding: utf-8 -*-
'''
Licencia BSD
Copyright (c) 2024 Infosync / LinkaForm.  
Todos los derechos reservados.

Se permite la redistribución y el uso en formas de código fuente y binario, con o sin modificaciones, siempre que se cumplan las siguientes condiciones:

1. Se debe conservar el aviso de copyright anterior, esta lista de condiciones y el siguiente descargo de responsabilidad en las redistribuciones del código fuente.
2. Se debe reproducir el aviso de copyright anterior, esta lista de condiciones y el siguiente descargo de responsabilidad en la documentación y/u otros materiales proporcionados con las distribuciones en formato binario.
3. Ni el nombre del Infosync ni los nombres de sus colaboradores pueden ser utilizados para respaldar o promocionar productos derivados de este software sin permiso específico previo por escrito.

'''

import sys, simplejson, re, unicodedata

from linkaform_api import settings
from lkf_addons.addons.base.app import Base


class Employee(Base):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
        # base.LKF_Base.__init__(self, settings, sys_argv=sys_argv)
        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)
        
        self.kwargs['MODULES'] = self.kwargs.get('MODULES',[])       
        if self.__class__.__name__ not in kwargs:
            self.kwargs['MODULES'].append(self.__class__.__name__)
        
        self.load('Location', **self.kwargs)

        self.name =  __class__.__name__
        self.settings = settings
        # forms
        self.CONF_AREA_EMPLEADOS = self.lkm.form_id('configuracion_areas_y_empleados', 'id')
        self.CONF_DEPARTAMENTOS_PUESTOS = self.lkm.form_id('configuracion_de_departamentos_y_puestos', 'id')
        self.EMPLEADOS = self.lkm.form_id('empleados','id')
        # catalgos
        self.EMPLOYEE = self.lkm.catalog_id('empleados')
        if not self.EMPLOYEE:
            self.EMPLOYEE = self.lkm.catalog_id('employee')
        self.EMPLOYEE_ID = self.EMPLOYEE.get('id')
        self.EMPLOYEE_OBJ_ID = self.EMPLOYEE.get('obj_id')

        self.TEAM = self.lkm.catalog_id('teams')
        self.TEAM_ID = self.TEAM.get('id')
        self.TEAM_OBJ_ID = self.TEAM.get('obj_id')

        self.PUESTOS = self.lkm.catalog_id('puestos')
        self.PUESTOS_ID = self.PUESTOS.get('id')
        self.PUESTOS_OBJ_ID = self.PUESTOS.get('obj_id')

        self.DEPARTAMENTOS = self.lkm.catalog_id('departamentos')
        self.DEPARTAMENTOS_ID = self.DEPARTAMENTOS.get('id')
        self.DEPARTAMENTOS_OBJ_ID = self.DEPARTAMENTOS.get('obj_id')

        self.CONF_AREA_EMPLEADOS_CAT = self.lkm.catalog_id('configuracion_areas_y_empleados')
        self.CONF_AREA_EMPLEADOS_CAT_ID = self.CONF_AREA_EMPLEADOS_CAT.get('id')
        self.CONF_AREA_EMPLEADOS_CAT_OBJ_ID = self.CONF_AREA_EMPLEADOS_CAT.get('obj_id')

        self.CONF_AREA_EMPLEADOS_AP_CAT = self.lkm.catalog_id('configuracion_areas_y_empleados_apoyo')
        self.CONF_AREA_EMPLEADOS_AP_CAT_ID = self.CONF_AREA_EMPLEADOS_AP_CAT.get('id')
        self.CONF_AREA_EMPLEADOS_AP_CAT_OBJ_ID = self.CONF_AREA_EMPLEADOS_AP_CAT.get('obj_id')

        self.CONF_DEPARTAMENTOS_PUESTOS_CAT = self.lkm.catalog_id('configuracion_de_departamentos_y_puestos')
        self.CONF_DEPARTAMENTOS_PUESTOS_CAT_ID = self.CONF_DEPARTAMENTOS_PUESTOS_CAT.get('id')
        self.CONF_DEPARTAMENTOS_PUESTOS_CAT_OBJ_ID = self.CONF_DEPARTAMENTOS_PUESTOS_CAT.get('obj_id')



        self.EMPLEADOS_JEFES_DIRECTOS = self.lkm.catalog_id('empleados_jefes_directos')
        self.EMPLEADOS_JEFES_DIRECTOS_ID = self.EMPLEADOS_JEFES_DIRECTOS.get('id')
        self.EMPLEADOS_JEFES_DIRECTOS_OBJ_ID = self.EMPLEADOS_JEFES_DIRECTOS.get('obj_id')

        self.employee_fields = {
            'address': '663a7e0fe48382c5b1230902',
            'area_default': '6653f2d49c6d89925dc04b27',
            'area_permiso': '6ad7eb02fe424836b2b5620d',
            'areas_group': '663cf9d77500019d1359eb9f',
            'cat_timezone': self.f['cat_timezone'],
            'city': '6654187fc85ce22aaf8bb070',
            'company': f"{self.COMPANY_OBJ_ID}.663a8153e48382c5b1230918",
            'curp': '663bcbe2274189281359eb72',
            'correo_empresarial': '663bd32d7fb8869bbc4d7f70',
            'department_code': '670f571af57af9032464176e',
            'email': '6653f3709c6d89925dc04b2f',
            'estatus_dentro_empresa': '663bcbe2274189281359eb77',
            'estatus_disponibilidad': '663bcbe2274189281359eb78',
            'fecha_nacimiento': '663bcbe2274189281359eb74',
            'genero': '663bcbe2274189281359eb75',
            'genero_jefes': '663bd5c0b6e749213859eb6f',
            'nss': '663bcbe2274189281359eb73',
            'picture': '663bcbe2274189281359eb70',
            'picture_jefes': '663bd4f719b0aab097e97cde',
            'puesto': self.CONF_DEPARTAMENTOS_PUESTOS_CAT_OBJ_ID,
            'rfc': '663bcbe2274189281359eb71',
            'status_en_empresa': '663bcbe2274189281359eb77',
            'team_name': '62c5ff0162a70c261328845d',
            'telefono1': '663bd32d7fb8869bbc4d7f72',
            'telefono2': '663bd32d7fb8869bbc4d7f71',
            'user_id': '663bd32d7fb8869bbc4d7f7b',
            'user_id_b': '663bd466b19b7fb7d9e97cdc',
            'user_id_id': '638a9a99616398d2e392a9f5',
            'user_id_jefes': '663bd466b19b7fb7d9e97cdc',
            'username': '6653f3709c6d89925dc04b2e',
            'usuario': self.USUARIOS_OBJ_ID,
            'usuario_email': f"{self.USUARIOS_OBJ_ID}.638a9a7767c332f5d459fc82",
            'usuario_telefono': f"{self.USUARIOS_OBJ_ID}.67be0c43a31e5161c47f2bba",
            'usuario_id': f"{self.USUARIOS_OBJ_ID}.638a9a99616398d2e392a9f5",
            'worker_code': '670f585bf844ff7bc357b1dc',
            'worker_code_jefes': '671a8fbae68fe659567224b0',
            'worker_department': '663bc4ed8a6b120eab4d7f1e',
            'worker_name': '62c5ff407febce07043024dd',
            'worker_name_b': '663bd36eb19b7fb7d9e97ccb',
            'worker_name_jefes': '663bd36eb19b7fb7d9e97ccb',
            'worker_position': '663bc4c79b8046ce89e97cf4',
            'worker_position_code': '670f57c281ad62446e641602',
                }

        f = {
            'area':'663e5d44f5b8a7ce8211ed0f',
            'areas_grupo': '663cf9d77500019d1359eb9f',
            'catalog_rol_empleado': '6a470634de711f1df3ec49b5',
            'departamento_empleado': '663bc4ed8a6b120eab4d7f1e',
            'grupo_puestos': '663c015f3ac46d98e8f27495',
            'location': '663e5c57f5b8a7ce8211ed0b',
            'nombre_area': '663e5d44f5b8a7ce8211ed0f',
            'nombre_area_salida': '663fb45992f2c5afcfe97ca8',
            'nombre_empleado': '62c5ff407febce07043024dd',
            'nombre_guardia_apoyo': '663bd36eb19b7fb7d9e97ccb',
            'puesto_empleado': '663bc4c79b8046ce89e97cf4',
            'roles_grupo': '6a8e10938910e8a112fbbc21',
            'ubicacion': '663e5c57f5b8a7ce8211ed0b',
        }
        if hasattr(self, 'f'):
            self.f.update(f)
        else:
            print('vaa  A IGUALSAR')
            self.f = f

        self.f.update(self.employee_fields)

    def _get_match_q(self, field_id, value):
        if type(value) == list:
            res  = {f"answers.{field_id}": {'$in':value}}
        else:
            res  = {f"answers.{field_id}": value}
        return res

    def _get_match_q_nested(self, field_id, value, max_depth=20):
        """
        LinkaForm a veces re-anida el valor de un campo de catalogo/lookup al
        volver a guardar el registro (ej. 30080 -> [30080] -> [[30080]] -> ...).
        Compara el campo contra `value` envuelto en 0 a `max_depth` listas de un
        solo elemento, sin importar que tan anidado haya quedado guardado.
        """
        candidates = [value]
        for _ in range(max_depth):
            candidates.append([candidates[-1]])
        return {f"answers.{field_id}": {'$in': candidates}}

    def _user_id_variants(self, user_id):
        """
        Un user_id como numero y como texto. Al editar un registro desde la web,
        LinkaForm puede guardar el user_id de un catalogo como texto ("16783")
        aunque el JWT y el resto de los registros lo traen como numero (16783).
        """
        variants = []
        for value in (user_id if isinstance(user_id, list) else [user_id]):
            if value in (None, ''):
                continue
            for v in (value, str(value).strip()):
                if isinstance(v, str) and v.isdigit():
                    variants += [v, int(v)]
                elif v not in (None, ''):
                    variants.append(v)
        return list(dict.fromkeys(variants))

    def _get_match_user_id(self, field_id, user_id, max_depth=20):
        """
        Match de un campo user_id sin importar si quedo guardado como numero o
        como texto, ni que tan anidado en listas (ver _get_match_q_nested).
        Si user_id es una lista no se anida, para no inflar el $in.
        """
        variants = self._user_id_variants(user_id)
        depth = 1 if isinstance(user_id, list) else max_depth
        candidates = list(variants)
        level = list(variants)
        for _ in range(depth):
            level = [[v] for v in level]
            candidates += level
        return {f"answers.{field_id}": {'$in': candidates}}

    def get_employee_data(self, name=None, user_id=None, username=None, email=None, phone=None, get_one=False, active=True):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.EMPLEADOS,
            }
        if active:
            match_query.update(self._get_match_q(self.employee_fields['estatus_dentro_empresa'], 'activo'))
        if name:
            match_query.update(self._get_match_q(self.f['worker_name'], name))
        if user_id:
            match_query.update(self._get_match_user_id(f"{self.USUARIOS_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id))
        if username:
            match_query.update(self._get_match_q(self.f['username'], username))
        if email:
            match_query.update(self._get_match_q(self.employee_fields['usuario_email'], email))
        if phone:
            phone = re.sub(r'\D', '', phone)
            phone = phone[-10:]
            match_query.update(
                {
                "$or": [
                    {f"answers.{self.employee_fields['telefono1']}": {"$regex": phone}},
                    {f"answers.{self.employee_fields['telefono2']}": {"$regex": phone}},
                    {f"answers.{self.employee_fields['usuario_telefono']}": {"$regex": phone}},
                    ]
                }
                )
        query = [
            {'$match': match_query },    
            {'$project': self.project_format(self.employee_fields)},
            {'$sort':{'worker_name':1}},
            ]
        res = self.format_cr_result(self.cr.aggregate(query), get_one=get_one)
        return res 

    # Variantes por letra para comparar sin importar acentos ni dieresis.
    _VARIANTES_LETRA = {
        'a': 'aáàäâ', 'e': 'eéèëê', 'i': 'iíìïî', 'o': 'oóòöô', 'u': 'uúùüû', 'n': 'nñ',
    }

    def _regex_palabra_flexible(self, palabra):
        r"""
        Regex de una palabra completa, sin importar mayusculas ni acentos.
        'ana' -> '(^|\s)[aáàäâAÁÀÄÂ][nñNÑ][aáàäâAÁÀÄÂ](\s|$)'
        """
        partes = []
        for letra in palabra:
            variantes = self._VARIANTES_LETRA.get(letra)
            partes.append(f"[{variantes}{variantes.upper()}]" if variantes else re.escape(letra))
        return r'(^|\s)' + ''.join(partes) + r'(\s|$)'

    def get_employee_by_name_flexible(self, name, min_palabras=2):
        """
        Busca un empleado activo cuyo nombre contenga todas las palabras de
        `name`, sin importar mayusculas, acentos ni el orden. Sirve cuando el
        nombre capturado no es exacto: "Brenda Uribe Salinas" encuentra a
        "Brenda Janeth Uribe Salinas".

        Solo regresa al empleado si hay UNO que coincide; si hay varios (o
        ninguno) regresa {} para no asignar a la persona equivocada. Pide al
        menos `min_palabras` palabras para no empatar con un solo nombre.
        """
        if not name:
            return {}
        texto = unicodedata.normalize('NFKD', str(name).lower())
        texto = ''.join(c for c in texto if not unicodedata.combining(c))
        palabras = [p for p in re.split(r'\s+', texto.strip()) if p]
        if len(palabras) < min_palabras:
            return {}
        campo = f"answers.{self.f['worker_name']}"
        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.EMPLEADOS,
            "$and": [{campo: {"$regex": self._regex_palabra_flexible(p), "$options": "i"}} for p in palabras],
        }
        match_query.update(self._get_match_q(self.employee_fields['estatus_dentro_empresa'], 'activo'))
        query = [
            {'$match': match_query},
            {'$limit': 2},
            {'$project': self.project_format(self.employee_fields)},
            ]
        res = self.format_cr_result(self.cr.aggregate(query))
        if len(res) != 1:
            return {}
        return res[0]

    def get_user_booth(self, search_default=True, turn_areas=True, **kwargs):
        """
        Obtiene las casetas del usuario, por ubicacion
        Busca en la forma de configuracion de areas y empeladsos
        Si la ubicacion no tiene areas regresa todas las areas de la ubicacion
        Returns:
        caseta (dict) :Diccionarion con llaves {'locaiont', 'area'}
        user_booths (list): lista con diccionario [ {'locaiont', 'area'}]
        """
        print('entra a get_user_booths')
        if kwargs.get('user_id'):
            user_id = kwargs['user_id']
        else:
            user_id = self.user.get('user_id')
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CONF_AREA_EMPLEADOS,
            }
        match_query.update(self._get_match_user_id(f"{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id))

        unwind = {'$unwind': f"$answers.{self.f['areas_group']}"}
        query= [
            {'$match': match_query },
            unwind,
            ]
        if search_default:
            query += [{'$match': {f"answers.{self.f['areas_group']}.{self.f['area_default']}":'default' }}]
        query += [
            {'$project':
                {'_id': 1,
                    'folio': "$folio",
                    'created_at': "$created_at",
                    'area': f"$answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['area']}",
                    'location': f"$answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
                    'employee': f"$answers.{self.EMPLOYEE_OBJ_ID}.{self.f['worker_name']}",
                    'marcada_como': f"$answers.{self.f['areas_group']}.{self.f['area_default']}",
                    }
            }
            ]
        res = self.format_cr(self.cr.aggregate(query))
        caseta = None
        user_booths = []
        location_areas = {}
        for x in res:
            location_areas[x['location']] = location_areas.get(x['location'], [])
            if x.get('area'):
                #agrupa las areas de las ubicacion, si la ubicacion no tiene area va regresar todas la areas de la ubicacion
                location_areas[x['location']].append(x['area'])
            if x['marcada_como'] == 'default' and not caseta:
                caseta = x
            else:
                user_booths.append(x)
        for ubicacion, areas in location_areas.items():
            if not areas:
                location_areas =  self.Location.get_areas_by_location(ubicacion)
                if not caseta and location_areas:
                    caseta = {'_id':None, 'location': ubicacion, 'area':location_areas[0]}
                elif caseta and caseta.get('location') == ubicacion and not caseta.get('area') and location_areas:
                    #! La caseta default ya existia pero sin area (Set solo con Ubicacion), se completa con la primer area de esa ubicacion.
                    caseta['area'] = location_areas[0]
                user_booths +=  [{'_id':None,'location': ubicacion, 'area': area} for area in location_areas]
        if not caseta:
            is_a_guard = self.check_user_is_a_guard(user_id)
            if not is_a_guard:
                return False, False
            msg = f'No existe caseta configurada para usuario id: {user_id}'
            self.LKFException(msg)
        return caseta, user_booths

    def get_ubicaciones_permitidas(self, user_id=None, username=None):
        """
        Ubicaciones y areas asignadas al empleado en configuracion_areas_y_empleados.
        Un item con ubicacion pero sin nombre de area significa acceso a TODAS
        las areas de esa ubicacion (sin_limite=True), misma semantica que
        get_user_booth.
        El empleado se resuelve por el user_id del jwt y, como llave secundaria,
        por username. El email no se usa: en el back no es unico.
        `escritura` es True si al menos un item de la ubicacion no esta marcado
        como Permiso = solo_lectura (vacio cuenta como escritura).
        Returns:
        {ubicacion: {'areas': [...], 'areas_default': [...],
                     'sin_limite': bool, 'es_default': bool,
                     'escritura': bool}}
        """
        if user_id is None:
            user_id = self.user.get('user_id')
        if username is None:
            username = self.user.get('username')

        identidades = []
        if user_id:
            identidades.append(
                self._get_match_user_id(f"{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id))
        if username:
            identidades.append(
                {f"answers.{self.EMPLOYEE_OBJ_ID}.{self.f['new_user_username']}": username})
        if not identidades:
            # sin identidad no se asume acceso a nada
            return {}

        match_query = {
            "deleted_at": {"$exists": False},
            "form_id": self.CONF_AREA_EMPLEADOS,
            "$or": identidades,
            }
        areas_path = self.f['areas_group']
        cat_obj_id = self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID

        permisos = {}
        for doc in self.cr.find(match_query, {f"answers.{areas_path}": 1}):
            for item in doc.get('answers', {}).get(areas_path, []) or []:
                area_cat = item.get(cat_obj_id, {}) or {}
                location = self.unlist(area_cat.get(self.f['location']))
                if not location:
                    continue
                area = self.unlist(area_cat.get(self.f['area']))
                es_default = item.get(self.f['area_default']) == 'default'
                solo_lectura = item.get(self.f['area_permiso']) == 'solo_lectura'
                permiso = permisos.setdefault(location, {
                    'areas': [],
                    'areas_default': [],
                    'sin_limite': False,
                    'es_default': False,
                    'escritura': False,
                    })
                if es_default:
                    permiso['es_default'] = True
                if not solo_lectura:
                    # basta un item con escritura para poder crear pases en la ubicacion
                    permiso['escritura'] = True
                if not area:
                    # ubicacion sin area: acceso a todas las areas de la ubicacion
                    permiso['sin_limite'] = True
                    continue
                if area not in permiso['areas']:
                    permiso['areas'].append(area)
                if es_default and area not in permiso['areas_default']:
                    permiso['areas_default'].append(area)
        return permisos

    def check_user_is_a_guard(self, user_id):
        query = [
            {"$match": {
                "deleted_at": {"$exists":False},
                "form_id": self.MENUS_FORM,
                **self._get_match_user_id(f"{self.USUARIOS_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id),
            }},
            {"$project": {
                "_id": 0,
                "menus": f"$answers.{self.menu_form_fields['elementos']}"
            }}
        ]
        response = self.format_cr(self.cr.aggregate(query))
        if response:
            menus = self.unlist(response).get('menus', [])
            unique_menus = set(menu.get(self.menu_form_fields['seccion']) for menu in menus)
            format_menus = list(unique_menus)
            return True if 'Turnos' in format_menus else False
        return False
    
    def get_employee_pic(self, user_id):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.EMPLEADOS,
            }
        match_query.update(self._get_match_user_id(f"{self.USUARIOS_OBJ_ID}.{self.employee_fields['user_id_id']}", user_id))
        query = [
            {'$match': match_query },
            {'$match': {
                f'answers.{self.USUARIOS_OBJ_ID}.{self.employee_fields["user_id_id"]}': {'$exists': True, '$not': {'$in': [None, '', 0, []]}}
            }},
            {'$project':{
                '_id':1,
                'user_id': {"$ifNull": [f"$answers.{self.USUARIOS_OBJ_ID}.{self.employee_fields['user_id_id']}", None]},
                'pic_url':{"$first":f"$answers.{self.employee_fields['picture']}"}
            }}
        ]
        users = self.format_cr_result(self.cr.aggregate(query))
        res = {}
        for usr in users:
            if type(usr['user_id']) == list:
                usr['user_id'] = usr['user_id'][0]
            res[usr['user_id']] = usr.get('pic_url',usr.get('file_url',{}))
        return res

    def get_users_by_location_area(self, location_name=None, area_name=None, user_id=None, **kwargs):
        match_query = {
            "deleted_at":{"$exists":False},
            "form_id": self.CONF_AREA_EMPLEADOS,
            }
        if user_id:
            field_id = f"{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}"
            match_query.update(self._get_match_user_id(field_id, user_id))
        unwind = {'$unwind': f"$answers.{self.f['areas_group']}"}
        query= [
            {'$match': match_query },
            unwind,
            ]
        unwind_query = {}
        if location_name:
            if type(location_name) == str:
                unwind_query.update({
                    f"answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}": location_name
                    })
            elif type(location_name) == list:
                unwind_query.update({
                    f"answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}": {"$in": location_name}
                    })
        if area_name:
            area_field = f"answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['area']}"
            #! Un Set con solo Ubicacion (sin area) representa "todas las areas de esa ubicacion".
            #! Si el area buscada pertenece a esa ubicacion, se incluyen tambien esos registros sin area.
            covers_all_areas = (
                type(location_name) == str
                and area_name in self.Location.get_areas_by_location(location_name)
                )
            if covers_all_areas:
                location_field = f"answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}"
                unwind_query.update({
                    "$or": [
                        {area_field: area_name},
                        {area_field: {"$in": [None, ""]}, location_field: location_name},
                        ]
                    })
            else:
                unwind_query.update({area_field: area_name})
        if kwargs.get('position'):
            positions = kwargs.get('position')
            match_query.update({
                f"answers.{self.EMPLOYEE_OBJ_ID}.{self.f['worker_position']}":{"$in":positions}
                })
            #TODO BUSCAR SOLO LOS DE ESTE PUESTO
        if not unwind_query:
            msg = "You musts specify either Location Name, Area Name or both"
            return self.LKFException(msg)
        query += [{'$match': unwind_query }]
        query += [
            {'$project':
                {'_id': 1,
                    'folio': "$folio",
                    'created_at': "$created_at",
                    'area': f"$answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['area']}",
                    'location': f"$answers.{self.f['areas_group']}.{self.Location.AREAS_DE_LAS_UBICACIONES_CAT_OBJ_ID}.{self.f['location']}",
                    'name': f"$answers.{self.EMPLOYEE_OBJ_ID}.{self.f['worker_name']}",
                    'user_id': {'$first':f"$answers.{self.EMPLOYEE_OBJ_ID}.{self.employee_fields['user_id_id']}"},
                    'marcada_como': f"$answers.{self.f['areas_group']}.{self.f['area_default']}",
                    'position': {"$first":f"$answers.{self.EMPLOYEE_OBJ_ID}.{self.f['worker_position']}"},
                    }
                },
            {"$group": {
                "_id": "$name",
                "id":           {"$first": "$_id"},
                "folio":        {"$first": "$folio"},
                "created_at":   {"$first": "$created_at"},
                "area":         {"$addToSet": "$area"},
                "location":     {"$first": "$location"},
                "user_id":      {"$first": "$user_id"},
                "marcada_como": {"$first": "$marcada_como"},
                "position":     {"$first": "$position"}
            }},
            {"$project": {
                "_id": "$id",
                "folio": 1,
                "created_at": 1,
                "area": 1,
                "location": 1,
                "name": "$_id",
                "user_id": 1,
                "marcada_como": 1,
                "position": 1
            }}
            ]
        return self.format_cr_result(self.cr.aggregate(query))
