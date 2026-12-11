# coding: utf-8
from .model import OperacionesModel


class Operaciones(OperacionesModel):

    def __init__(self, settings, folio_solicitud=None, sys_argv=None, use_api=False, **kwargs):
        super().__init__(settings, sys_argv=sys_argv, use_api=use_api, **kwargs)
        # La lógica de Tareas (lista, detalle, alta, estatus, comentarios) vive en
        # el servicio de lkf-sanic-apps (addons/operaciones). Aquí solo el modelo.
