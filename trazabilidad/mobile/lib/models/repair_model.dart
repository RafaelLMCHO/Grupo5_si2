// CU-041: reparaciones del consumidor (GET /repairs/mine).

/// Fecha dd/MM/yyyy HH:mm sin depender de `intl`.
String formatearFechaHora(DateTime? f) {
  if (f == null) return '—';
  String d(int n) => n.toString().padLeft(2, '0');
  return '${d(f.day)}/${d(f.month)}/${f.year} ${d(f.hour)}:${d(f.minute)}';
}

String abreviarHash(String hash) =>
    hash.length > 20 ? '${hash.substring(0, 10)}...${hash.substring(hash.length - 6)}' : hash;

class RepuestoModel {
  final String descripcion;
  final int cantidad;
  final double subtotalusd;

  RepuestoModel({required this.descripcion, required this.cantidad, required this.subtotalusd});

  factory RepuestoModel.fromJson(Map<String, dynamic> json) {
    return RepuestoModel(
      descripcion: json['descripcion']?.toString() ?? '',
      cantidad: int.tryParse(json['cantidad']?.toString() ?? '') ?? 1,
      subtotalusd: double.tryParse(json['subtotalusd']?.toString() ?? '') ?? 0,
    );
  }
}

class RepairModel {
  /// Orden de los pasos del proceso (el indicador del detalle se arma con esto).
  static const List<String> pasos = ['recibido', 'en_diagnostico', 'en_reparacion', 'listo', 'entregado'];

  static const Map<String, String> etiquetas = {
    'recibido': 'Recibido',
    'en_diagnostico': 'En diagnóstico',
    'en_reparacion': 'En reparación',
    'listo': 'Listo para retirar',
    'entregado': 'Entregado',
    'rechazado': 'Rechazado',
  };

  final int idorden;
  final String codigoorden;
  final String? numeroserie;
  final String? modelo;
  final String estado;
  final String descripcionfalla;
  final String? diagnostico;
  final double costousd;
  final bool cubiertagarantia;
  final double totalrepuestosusd;
  final DateTime? fechaingreso;
  final DateTime? fechaestimada;
  final DateTime? fechaentrega;
  final String? txhash;
  final List<RepuestoModel> repuestos;

  RepairModel({
    required this.idorden,
    required this.codigoorden,
    this.numeroserie,
    this.modelo,
    required this.estado,
    required this.descripcionfalla,
    this.diagnostico,
    required this.costousd,
    required this.cubiertagarantia,
    required this.totalrepuestosusd,
    this.fechaingreso,
    this.fechaestimada,
    this.fechaentrega,
    this.txhash,
    required this.repuestos,
  });

  factory RepairModel.fromJson(Map<String, dynamic> json) {
    return RepairModel(
      idorden: json['idorden'] is int ? json['idorden'] : int.parse(json['idorden'].toString()),
      codigoorden: json['codigoorden']?.toString() ?? '',
      numeroserie: json['numeroserie']?.toString(),
      modelo: json['modelo']?.toString(),
      estado: json['estado']?.toString() ?? 'recibido',
      descripcionfalla: json['descripcionfalla']?.toString() ?? '',
      diagnostico: json['diagnostico']?.toString(),
      costousd: double.tryParse(json['costousd']?.toString() ?? '') ?? 0,
      cubiertagarantia: json['cubiertagarantia'] == true,
      totalrepuestosusd: double.tryParse(json['totalrepuestosusd']?.toString() ?? '') ?? 0,
      fechaingreso: DateTime.tryParse(json['fechaingreso']?.toString() ?? ''),
      fechaestimada: DateTime.tryParse(json['fechaestimada']?.toString() ?? ''),
      fechaentrega: DateTime.tryParse(json['fechaentrega']?.toString() ?? ''),
      txhash: json['txhash']?.toString(),
      repuestos: (json['repuestos'] as List? ?? [])
          .map((e) => RepuestoModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  String get etiquetaEstado => etiquetas[estado] ?? estado;

  /// Posición del estado en el indicador de pasos (-1 si la orden fue rechazada).
  int get pasoActual => pasos.indexOf(estado);
}
