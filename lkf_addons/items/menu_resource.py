# coding: utf-8
import os
import time

import simplejson

from lkf_addons import items
from lkf_addons.items import ADDONS_PATH, MODULES_PATH


# Catalogo maestro de menus (modulo base) y el archivo cuyo mapping de columnas se usa
# cuando el archivo de un modulo no trae uno propio.
MENU_CATALOG = 'elementos_menu'
DEFAULT_MAPPING_FILE = f'{ADDONS_PATH}/base/items/catalogs/Base/elementos_menu_data.xml'


class MenuResource(items.Items):
    """ Instala los menus de un modulo en el catalogo ELEMENTOS_MENU.

    Cada archivo de <modulo>/items/menus/ es un JSON (como los *_data.xml de catalogos) con la
    spreadsheet_url de la hoja de Google y, opcional, el mapping columna -> field_id (si falta se
    usa el del catalogo base). Cada archivo queda en LKFModules como item_type 'menu' con
    status 'installed'; mientras siga installed se salta, salvo con -f.

    La personalizacion por cuenta es la de siempre: el archivo en addons/<modulo>/items/menus
    aplica a todas las cuentas y el de la rama de la cuenta en modules/<modulo>/items/menus solo
    a esa cuenta. """

    ITEM_TYPE = 'menu'

    def get_menu_files(self, all_items, parent_path=None):
        files = {}
        for entry in all_items:
            if isinstance(entry, dict):
                folder = list(entry.keys())[0]
                folder = f'{parent_path}/{folder}' if parent_path else folder
                files.update(self.get_menu_files(list(entry.values())[0], parent_path=folder))
                continue
            name, _, ext = entry.rpartition('.')
            if ext not in ('xml', 'json') or not name:
                continue
            rel = f'{parent_path}/{entry}' if parent_path else entry
            files[rel] = {'name': name, 'file': entry, 'path': parent_path or ''}
        return files

    def instalable_menus(self, install_order=None):
        menus = self.get_menu_files(self.get_anddons_and_modules_items('menus'))
        order = [x for x in (install_order or []) if x in menus]
        order += sorted(x for x in menus if x not in order)
        return {'install_order': order, 'files': menus}

    def _resolve_file(self, rel):
        """ El archivo de modules (rama de la cuenta) manda sobre el de addons. """
        for base in (MODULES_PATH, ADDONS_PATH):
            candidate = f'{base}/{self.module}/items/menus/{rel}'
            if os.path.isfile(candidate):
                return candidate
        return None

    def _read(self, path):
        with open(path, 'r') as handle:
            return simplejson.loads(handle.read())

    def install_menus(self, instalable_menus, **kwargs):
        print('********************* Installing Menus **************************')
        force = kwargs.get('force')
        catalog_id = self.lkf.catalog_id(MENU_CATALOG, info='id')
        if not catalog_id:
            print(f'No se encontro el catalogo {MENU_CATALOG}: instala primero el modulo base (-m base -i catalogs).')
            return []
        response = []
        files = instalable_menus.get('files', {})
        for rel in instalable_menus.get('install_order', []):
            detail = files[rel]
            path = self._resolve_file(rel)
            if not path:
                print(f'File not found {rel}, continue')
                continue
            item_name = rel.rsplit('.', 1)[0]
            query = {'module': self.module, 'item_type': self.ITEM_TYPE, 'item_name': item_name}
            item = self.lkf.serach_module_item(query)
            if item and item.get('status') == 'installed' and not force:
                print(f'Menu {item_name}: already installed, skip (use -f to reload)')
                response.append({'item_name': item_name, 'install_status': 'unchanged'})
                continue
            data = self._read(path)
            spreadsheet_url = data.get('spreadsheet_url')
            if not str(spreadsheet_url or '').startswith('http'):
                print(f'Menu {item_name}: the file has no spreadsheet_url yet (put the Google Sheet link), continue')
                continue
            mapping = data.get('mapping') or self._read(DEFAULT_MAPPING_FILE)['mapping']
            if item and force:
                print('WARNING: la carga de la hoja es aditiva; si las filas ya estaban en ELEMENTOS_MENU '
                      'quedaran duplicadas. Vacia antes las de esta hoja (Configuracion > Menus).')
            print(f'Installing Menu: {item_name} ({path})', flush=True)
            res = self.lkf_api.catalog_load_rows(catalog_id, mapping, spreadsheet_url)
            if res.get('status_code') != 202:
                print(f'Menu {item_name}: could not load the sheet:', res)
                response.append({'item_name': item_name, 'install_status': 'error', 'res': res})
                continue
            now = int(time.time())
            doc = dict(query)
            doc.update({
                'status': 'installed',
                'item_version': self.lkf_api.get_md5hash(path),
                'spreadsheet_url': spreadsheet_url,
                'local_path': detail['path'],
                'updated_at': now,
                'updated_by': self.lkf.get_user_data(),
            })
            if item:
                self.lkf.update({'_id': item['_id']}, doc)
            else:
                doc.update({'created_at': now, 'created_by': self.lkf.get_user_data()})
                self.lkf.create(doc)
            response.append({'item_name': item_name, 'install_status': 'installed'})
        return response
