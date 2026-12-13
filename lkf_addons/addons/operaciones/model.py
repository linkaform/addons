# coding: utf-8
from lkf_addons.addons.base.app import Base


class OperacionesModel(Base):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)
        self.name = __class__.__name__
        self.settings = settings

        # Forms
        self.TAREAS_FORM = self.lkm.form_id('tareas', 'id')
        # Configuración de Tareas: un registro por cuenta con los roles supervisores
        # (grupo con el catálogo Rol de base: ROL_CAT_OBJ_ID y self.f['rol'] ya
        # vienen de Base) y cuáles de ellos son administradores. Si hay más de un
        # registro, se usa el más reciente.
        self.CONFIGURACION_TAREAS_FORM = self.lkm.form_id('configuracion_de_tareas', 'id')

        # Catálogos
        # Responsable usa el catálogo empleados del módulo employee; su field_id en la
        # forma es el obj_id del catálogo, por eso se usa EMPLEADOS_CAT_OBJ_ID y no self.f.
        self.EMPLEADOS_CAT        = self.lkm.catalog_id('empleados')
        self.EMPLEADOS_CAT_ID     = self.EMPLEADOS_CAT.get('id')
        self.EMPLEADOS_CAT_OBJ_ID = self.EMPLEADOS_CAT.get('obj_id')
        # Lugar de la tarea: bloque del catálogo Áreas de las Ubicaciones (módulo location),
        # el mismo de "Lugar del incidente" de Incidencias. En la forma su field_id es el
        # obj_id del catálogo y los subcampos son self.f['ubicacion'] y self.f['area'] (Base).
        # Respuesta: {AREAS_UBICACIONES_CAT_OBJ_ID: {self.f['ubicacion']: ..., self.f['area']: ...}}
        self.AREAS_UBICACIONES_CAT        = self.lkm.catalog_id('areas_de_las_ubicaciones')
        self.AREAS_UBICACIONES_CAT_ID     = self.AREAS_UBICACIONES_CAT.get('id')
        self.AREAS_UBICACIONES_CAT_OBJ_ID = self.AREAS_UBICACIONES_CAT.get('obj_id')
        # Especialidades (operaciones/items/catalogs/Operaciones/especialidades.xml),
        # con semilla de Google Sheets en especialidades_data.xml.
        # Respuesta: {ESPECIALIDADES_CAT_OBJ_ID: {self.f['especialidad']: 'Mantenimiento'}}
        self.ESPECIALIDADES_CAT        = self.lkm.catalog_id('especialidades')
        self.ESPECIALIDADES_CAT_ID     = self.ESPECIALIDADES_CAT.get('id')
        self.ESPECIALIDADES_CAT_OBJ_ID = self.ESPECIALIDADES_CAT.get('obj_id')

        # Campos de la forma Tareas (operaciones/items/forms/Operaciones/tareas.xml).
        # El folio (TA-00001) es el folio nativo del registro y el creador es el
        # created_by de la metadata: no tienen campo en la forma.
        # Folio: instalar la forma por API deja la config (prefix TA-) pero los
        # registros salen con el folio por defecto (74376931-10): xml_to_json
        # convierte <suffix /> en None y LinkaForm solo arma el folio con suffix ''.
        # Tras CADA instalación (también reinstalar) hay que abrir la forma en
        # LinkaForm, Options > Folio, y dar Save, que deja suffix ''.
        # Al reinstalar en una cuenta que ya tiene folios, el instalador también deja
        # next en 1 (el del XML): antes de guardar, poner Next = el último folio emitido
        # (ese número es el último usado: el siguiente sale +1; con 11 salió TA-00012).
        # Con 1 se repetirían los folios que ya existen.
        # Dentro del catálogo empleados: Nombre completo (62c5ff407febce07043024dd),
        # Id de Usuario, Username y Email; los de usuario ya los mapea Base
        # (new_user_id, new_user_email) y Nombre completo es worker_name.
        self.f.update({
            'tarea_titulo':            '6b18d9afe7e806caa7850001',
            'tarea_descripcion':       '6b18d9afc915486f61b00002',
            'tarea_fecha_compromiso':  '6b18d9afb254e8ddfab30003',
            'tarea_prioridad':         '6b18d9af2724b3507e810004',
            'tarea_estatus':           '6b18d9af15d8551b2f900005',
            'tarea_fecha_cierre':      '6b18d9af363b8f508ec20006',
            'tarea_fotos':             '6b196b8a87b074864bc80011',
            'tarea_evidencias':        '6b18d9af284497cc93300007',
            'tarea_comentarios':       '6b18d9afed84f9f65a100008',
            'tarea_comentario_texto':  '6b18d9af25406d6e91330009',
            'tarea_comentario_fotos':  '6b196b8ad8175d1a3d9f0012',
            'tarea_comentario_archivos': '6b196b8a531bc3e972230013',
            'tarea_comentario_autor':  '6b18d9af3571281c1d03000a',
            'tarea_comentario_user_id': '6b18dc67e82576bb397e000f',
            'tarea_comentario_fecha':  '6b18d9af092c71d31d17000b',
            'tarea_comentario_tipo':   '6b18d9af73bd644def9a000c',
            'tarea_origen_tipo':       '6b18d9af81af5529ee2c000d',
            'tarea_origen_id':         '6b18d9af53f3cd5715b2000e',
            # Spec operaciones-002: tipo, causa, tiempos, espera, descarte y fotos de cierre
            'tarea_tipo':              '6b1b95c5a34ac746015a2b12',
            'tarea_causa_raiz':        '6b1b95c5a34ac746015a2b13',
            'tarea_tomada_en':         '6b1b95c5a34ac746015a2b14',
            'tarea_pausada_desde':     '6b1b95c5a34ac746015a2b15',
            'tarea_tiempo_pausado':    '6b1b95c5a34ac746015a2b16',
            'tarea_motivo_espera':     '6b1b95c5a34ac746015a2b17',
            'tarea_proxima_revision':  '6b1b95c5a34ac746015a2b18',
            'tarea_motivo_descarte':   '6b1b95c5a34ac746015a2b19',
            'tarea_justificacion_descarte': '6b1b95c5a34ac746015a2b1a',
            'tarea_fotos_cierre':      '6b1b95c5a34ac746015a2b1b',
            'tarea_comentario_evento': '6b1b95c5a34ac746015a2b1c',
            'tarea_comentario_detalle': '6b1b95c5a34ac746015a2b1d',
            # Spec operaciones-013: campos propios de los tipos de solicitud (todos opcionales en la
            # forma; el backend exige cada uno al tipo que lo lleva) y archivos de cierre
            'tarea_estado_ocurrencia': '6b1b95c5a34ac746015a2b1e',
            'tarea_siniestro':         '6b1b95c5a34ac746015a2b1f',
            'tarea_afectado':          '6b1b95c5a34ac746015a2b20',
            'tarea_estado_origen':     '6b1b95c5a34ac746015a2b21',
            'tarea_estado_destino':    '6b1b95c5a34ac746015a2b22',
            'tarea_viaje_inicio':      '6b1b95c5a34ac746015a2b23',
            'tarea_viaje_termino':     '6b1b95c5a34ac746015a2b24',
            'tarea_viaje_motivo':      '6b1b95c5a34ac746015a2b25',
            'tarea_archivos_cierre':   '6b1b95c5a34ac746015a2b26',
            # Catálogo Especialidades
            'especialidad':            '6b1b8c369fde6f79787f40c6',
            'especialidad_estatus':    '6b1b8c369fde6f79787f40c7',
            # Configuración de Tareas: grupo Roles supervisores (el rol es self.f['rol']) y, en cada
            # renglón, Administrador (radio: 'si' | 'no'), que marca al rol como administrador.
            'config_roles_supervisores': '6b1b8c369fde6f79787f40c8',
            'config_rol_administrador': '6b1b8c369fde6f79787f40c9',
            # Configuración de Tareas, spec operaciones-013: grupo "Tipos habilitados". Cada renglón
            # trae el tipo de solicitud (select), su responsable por defecto (bloque del catálogo
            # empleados: su field_id es EMPLEADOS_CAT_OBJ_ID y sus subcampos son los del catálogo) y
            # su prioridad por defecto (radio).
            'config_tipos_habilitados': '6b1b8c369fde6f79787f40ca',
            'config_tipo_solicitud':    '6b1b8c369fde6f79787f40cb',
            'config_tipo_prioridad':    '6b1b8c369fde6f79787f40cc',
        })
