# coding: utf-8
from lkf_addons.addons.base.app import Base


class OperacionesModel(Base):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)
        self.name = __class__.__name__
        self.settings = settings

        # Forms
        self.TAREAS_FORM = self.lkm.form_id('tareas', 'id')

        # Catálogos
        # Responsable usa el catálogo empleados del módulo employee; su field_id en la
        # forma es el obj_id del catálogo, por eso se usa EMPLEADOS_CAT_OBJ_ID y no self.f.
        self.EMPLEADOS_CAT        = self.lkm.catalog_id('empleados')
        self.EMPLEADOS_CAT_ID     = self.EMPLEADOS_CAT.get('id')
        self.EMPLEADOS_CAT_OBJ_ID = self.EMPLEADOS_CAT.get('obj_id')

        # Campos de la forma Tareas (operaciones/items/forms/Operaciones/tareas.xml).
        # El folio (TA-00001) es el folio nativo del registro y el creador es el
        # created_by de la metadata: no tienen campo en la forma.
        # Folio: instalar la forma por API deja la config (prefix TA-) pero los
        # registros salen con el folio por defecto (74376931-10): xml_to_json
        # convierte <suffix /> en None y LinkaForm solo arma el folio con suffix ''.
        # Tras CADA instalación (también reinstalar) hay que abrir la forma en
        # LinkaForm, Options > Folio, y dar Save, que deja suffix ''.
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
        })
