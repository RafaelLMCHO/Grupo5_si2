// CU-043: transferencia de propiedad de un dispositivo.

class TransferModel {
  static const Map<String, String> etiquetas = {
    'pendiente': 'Pendiente',
    'aceptada': 'Aceptada',
    'rechazada': 'Rechazada',
    'cancelada': 'Cancelada',
    'vencida': 'Vencida',
  };

  final int idtransferencia;
  final int idunidad;
  final String? numeroserie;
  final String? modelo;
  final int idcedente;
  final String? cedentenombre;
  final int? idreceptor;
  final String? receptornombre;
  final String? codigo; // solo lo recibe el cedente
  final String estado;
  final DateTime fechasolicitud;
  final DateTime fechavencimiento;
  final DateTime? fecharespuesta;
  final String? nota;
  final String? txhash;

  TransferModel({
    required this.idtransferencia,
    required this.idunidad,
    this.numeroserie,
    this.modelo,
    required this.idcedente,
    this.cedentenombre,
    this.idreceptor,
    this.receptornombre,
    this.codigo,
    required this.estado,
    required this.fechasolicitud,
    required this.fechavencimiento,
    this.fecharespuesta,
    this.nota,
    this.txhash,
  });

  factory TransferModel.fromJson(Map<String, dynamic> json) {
    int entero(dynamic v) => v is int ? v : int.parse(v.toString());
    return TransferModel(
      idtransferencia: entero(json['idtransferencia']),
      idunidad: entero(json['idunidad']),
      numeroserie: json['numeroserie']?.toString(),
      modelo: json['modelo']?.toString(),
      idcedente: entero(json['idcedente']),
      cedentenombre: json['cedentenombre']?.toString(),
      idreceptor: json['idreceptor'] == null ? null : entero(json['idreceptor']),
      receptornombre: json['receptornombre']?.toString(),
      codigo: json['codigo']?.toString(),
      estado: json['estado']?.toString() ?? 'pendiente',
      fechasolicitud: DateTime.tryParse(json['fechasolicitud']?.toString() ?? '') ?? DateTime.now(),
      fechavencimiento: DateTime.tryParse(json['fechavencimiento']?.toString() ?? '') ?? DateTime.now(),
      fecharespuesta: DateTime.tryParse(json['fecharespuesta']?.toString() ?? ''),
      nota: json['nota']?.toString(),
      txhash: json['txhash']?.toString(),
    );
  }

  String get etiquetaEstado => etiquetas[estado] ?? estado;
  bool get esPendiente => estado == 'pendiente';
}

/// Dispositivo que el consumidor posee hoy (GET /transfers/my-devices).
class OwnedDeviceModel {
  final int idunidad;
  final String numeroserie;
  final String? modelo;
  final bool transferenciaPendiente;

  OwnedDeviceModel({
    required this.idunidad,
    required this.numeroserie,
    this.modelo,
    required this.transferenciaPendiente,
  });

  factory OwnedDeviceModel.fromJson(Map<String, dynamic> json) {
    return OwnedDeviceModel(
      idunidad: json['idunidad'] is int ? json['idunidad'] : int.parse(json['idunidad'].toString()),
      numeroserie: json['numeroserie']?.toString() ?? '',
      modelo: json['modelo']?.toString(),
      transferenciaPendiente: json['transferencia_pendiente'] == true,
    );
  }
}

/// Vista previa para el receptor antes de aceptar (GET /transfers/by-code/{codigo}).
class TransferPreviewModel {
  final int idtransferencia;
  final String estado;
  final DateTime fechavencimiento;
  final String? numeroserie;
  final String? modelo;
  final String? cedentenombre;

  TransferPreviewModel({
    required this.idtransferencia,
    required this.estado,
    required this.fechavencimiento,
    this.numeroserie,
    this.modelo,
    this.cedentenombre,
  });

  factory TransferPreviewModel.fromJson(Map<String, dynamic> json) {
    return TransferPreviewModel(
      idtransferencia: json['idtransferencia'] is int
          ? json['idtransferencia']
          : int.parse(json['idtransferencia'].toString()),
      estado: json['estado']?.toString() ?? 'pendiente',
      fechavencimiento: DateTime.tryParse(json['fechavencimiento']?.toString() ?? '') ?? DateTime.now(),
      numeroserie: json['numeroserie']?.toString(),
      modelo: json['modelo']?.toString(),
      cedentenombre: json['cedentenombre']?.toString(),
    );
  }
}
