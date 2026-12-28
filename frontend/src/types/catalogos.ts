export interface CatalogoItem {
  id: string;
  label: string;
  paneles?: string[];
  vidrios?: string[];
}

export interface TarifaTecnologia {
  id: string;
  label: string;
  precio_seccion_cop: number;
}

export interface TarifasResponse {
  moneda: 'COP';
  version: string;
  tecnologias: TarifaTecnologia[];
  incremento_seguridad_laterales_cop: number;
  incremento_seguridad_laterales_unidad: string;
  reglas_pendientes: string[];
}

export interface ProductoCatalogo {
  id: string;
  label: string;
  tipo: 'polarizado' | 'pelicula' | 'servicio';
  tecnologia_id?: string | null;
  material?: 'polarizado' | 'pelicula_seguridad' | null;
  tarifable: boolean;
}

export interface PiezaExhibida {
  id: string;
  sku: string;
  caja: number;
  parte: number;
  ancho_mm: number;
  saldo_cm: number | null;
  estado: string;
  tecnologia_id: string;
  opacidad_id: string;
  material: string;
  etiqueta: string;
}

export interface CatalogosResponse {
  servicio: string;
  tecnologias: CatalogoItem[];
  opacidades: CatalogoItem[];
  instaladores: CatalogoItem[];
  tipos_factura: CatalogoItem[];
  vidrios: CatalogoItem[];
  tarifas: TarifasResponse;
  productos?: ProductoCatalogo[];
  piezas_exhibidas?: PiezaExhibida[];
}

export interface SchemaStatusResponse {
  save_enabled: boolean;
  write_enabled: boolean;
  schema_ready: boolean;
  missing_requirements: string[];
  admin_emails_configured: boolean;
  auth_ready: boolean;
  reasons: string[];
}
