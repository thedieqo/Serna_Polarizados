export interface InstalacionBase {
  tipo_servicio: 'polarizado' | 'pelicula_seguridad' | 'ambos' | 'otros';
  opacidad?: string | null;
  zonas: Array<Record<string, any>>;
  asignaciones_instaladores: Array<Record<string, any>>;
  retiro_material_anterior: boolean;
  observaciones?: string | null;
  estado: 'programado' | 'en_proceso' | 'finalizado' | 'anulado';
}

export interface InstalacionCreate extends InstalacionBase {
  vehiculo_id: number;
  fecha?: string | null;
}

export interface InstalacionRead extends InstalacionBase {
  id: number;
  vehiculo_id: number;
  fecha: string;
  created_at: string;
  updated_at?: string | null;
}

export type Instalacion = InstalacionRead;

export interface RegistroClienteInput {
  documento: string;
  nombre: string;
  contacto?: string | null;
  telefono?: string | null;
  email?: string | null;
}

export interface RegistroVehiculoInput {
  vehiculo_id?: number | null;
  placa: string;
  marca: string;
  descripcion?: string | null;
}

export interface DetalleVidrioInput {
  vidrio_id: string;
  panel?: string | null;
  producto_factura?: string | null;
  opacidad_factura_id?: string;
  ancho_cm?: number;
  largo_cm?: number;
  producto_solicitado?: string | null;
  tecnologia_id: string;
  opacidad_id: string;
  instalador_id: string;
  pelicula_seguridad?: boolean;
  grupo?: "cuatro_laterales" | null;
  pieza_id?: string | null;
  material_sku?: string | null;
}

export interface RegistroInstalacionCreate {
  iniciar_proceso?: boolean;
  recepcion_id?: string;
  total_acordado_cop?: number;
  cliente: RegistroClienteInput;
  vehiculo: RegistroVehiculoInput;
  tipo_factura: string;
  fecha?: string | null;
  retiro_material_anterior?: boolean;
  observaciones?: string | null;
  estado?: 'programado';
  detalles: DetalleVidrioInput[];
  tipo_descuento?: 'ninguno' | 'referido' | 'agenda' | 'especial';
  referido_placa?: string | null;
  descuento_cop?: number;
  motivo_descuento?: string | null;
  pagos?: PagoInput[];
}

export interface DesgloseConcepto {
  concepto: string;
  detalle: string;
  secciones: number | null;
  tarifa_unitaria_cop: number | null;
  importe_cop: number | null;
  estado: 'definido' | 'pendiente';
  motivo_pendiente: string | null;
}

export interface PagoInput {
  medio: string;
  monto_cop: number;
  referencia?: string | null;
}
export interface Referido {
  disponible: boolean; placa: string; nombre?: string; motivo: string; usado_en?: string;
}
export interface Cobro {
  referido?: Referido;
  subtotal_cop: number | null;
  descuento_cop: number;
  motivo_descuento: string | null;
  total_cop: number | null;
  pagado_cop: number;
  saldo_cop: number | null;
  comision_admin_cop: number | null;
  pagos: PagoInput[];
}
export interface DesglosePrecios {
  servicios_adicionales?: {producto:string;estado:string;honorarios_cop:number|null}[];
  recepcion_cliente?: {productos:string[];tipo_documento:string;total_cop:number};
  cobro?: Cobro | null;
  mano_obra?: Array<{ instalador: string; vidrio: string; panel: string | null; valor_cop: number }>;
  garantia?: { anos: number; desde: string; hasta: string } | null;
  moneda: 'COP';
  version: string;
  estado: 'definido' | 'pendiente';
  total_cop: number | null;
  etiqueta_total: string;
  conceptos: DesgloseConcepto[];
}

export interface RegistroVidrioResumen {
  vidrio: string;
  panel?: string | null;
  tecnologia: string;
  opacidad: string;
  instalador: string;
}

export interface RegistroInstalacionPreview {
  cliente: Record<string, string | null>;
  vehiculo: Record<string, string | null>;
  tipo_factura: string;
  cantidad_vidrios: number;
  tecnologias_utilizadas: string[];
  detalles: RegistroVidrioResumen[];
  desglose: DesglosePrecios;
  guardado_habilitado: boolean;
  motivos: string[];
}

export interface RegistroInstalacionResult {
  instalacion_id: number;
  cliente_id: number;
  vehiculo_id: number;
  cliente_reutilizado: boolean;
  vehiculo_reutilizado: boolean;
  detalles_guardados: number;
}

export interface HistorialInstalacion {
  id: number;
  fecha: string;
  estado: string;
  tipo_servicio: string;
  cliente_documento: string;
  cliente_nombre: string;
  vehiculo_placa: string;
  vehiculo_marca?: string | null;
  vehiculo_descripcion?: string | null;
}

export interface HistorialResponse {
  items: HistorialInstalacion[];
  total: number;
  skip: number;
  limit: number;
  q?: string | null;
}

export interface InstalacionDetalle extends HistorialInstalacion {
  referido?: Referido;
  cliente_email?: string | null;
  cliente_telefono?: string | null;
  tipo_factura?: string | null;
  detalles_vidrios?: Array<{
    vidrio: string | null;
    panel: string | null;
    tecnologia: string | null;
    opacidad: string | null;
    instaladores: string[];
  }>;
  retiro_material_anterior: boolean;
  observaciones?: string | null;
  tecnologias: string[];
  vidrios: string[];
  opacidades: string[];
  instaladores: string[];
  desglose_precios?: DesglosePrecios | null;
  tarifas_aplicadas?: Record<string, unknown> | null;
  moneda?: string | null;
  precio_estado?: string | null;
  precio_total_cop?: number | null;
}
