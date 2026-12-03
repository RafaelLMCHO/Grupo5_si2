import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/api_config.dart';
import '../core/secure_storage.dart';
import '../models/transfer_model.dart';

class TransferService {
  static Future<Map<String, String>> _getHeaders() async {
    final token = await SecureStorageService.getToken();
    return {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  /// El backend responde `{"detail": "..."}` en español (o una lista de errores de validación).
  static Exception _error(dynamic body, String porDefecto) {
    final detail = body is Map ? body['detail'] : null;
    if (detail is String) return Exception(detail);
    if (detail is List && detail.isNotEmpty) {
      final msgs = detail
          .map((d) => (d is Map ? d['msg'] : d).toString().replaceFirst('Value error, ', ''))
          .join(' ');
      return Exception(msgs);
    }
    return Exception(porDefecto);
  }

  static Future<dynamic> _decode(http.Response response) async =>
      jsonDecode(utf8.decode(response.bodyBytes));

  /// Transferencias propias, como cedente o como receptor.
  static Future<List<TransferModel>> fetchMine() async {
    final response = await http
        .get(Uri.parse('${ApiConfig.transfers}?limit=100'), headers: await _getHeaders())
        .timeout(const Duration(seconds: 10));
    final body = await _decode(response);
    if (response.statusCode == 200) {
      return (body['items'] as List? ?? [])
          .map((e) => TransferModel.fromJson(e as Map<String, dynamic>))
          .toList();
    }
    throw _error(body, 'Error al cargar tus transferencias');
  }

  /// Dispositivos que el consumidor posee hoy (dueño actual).
  static Future<List<OwnedDeviceModel>> fetchMyDevices() async {
    final response = await http
        .get(Uri.parse('${ApiConfig.transfers}/my-devices'), headers: await _getHeaders())
        .timeout(const Duration(seconds: 10));
    final body = await _decode(response);
    if (response.statusCode == 200) {
      return (body['items'] as List? ?? [])
          .map((e) => OwnedDeviceModel.fromJson(e as Map<String, dynamic>))
          .toList();
    }
    throw _error(body, 'Error al cargar tus dispositivos');
  }

  static Future<TransferModel> create(int idunidad, {String? nota}) async {
    final response = await http
        .post(
          Uri.parse(ApiConfig.transfers),
          headers: await _getHeaders(),
          body: jsonEncode({
            'idunidad': idunidad,
            if (nota != null && nota.trim().isNotEmpty) 'nota': nota.trim(),
          }),
        )
        .timeout(const Duration(seconds: 15));
    final body = await _decode(response);
    if (response.statusCode == 201) return TransferModel.fromJson(body as Map<String, dynamic>);
    throw _error(body, 'No se pudo crear la transferencia');
  }

  static Future<TransferPreviewModel> previewByCode(String codigo) async {
    final response = await http
        .get(Uri.parse('${ApiConfig.transfers}/by-code/${Uri.encodeComponent(codigo.trim())}'),
            headers: await _getHeaders())
        .timeout(const Duration(seconds: 10));
    final body = await _decode(response);
    if (response.statusCode == 200) return TransferPreviewModel.fromJson(body as Map<String, dynamic>);
    throw _error(body, 'Código de transferencia no válido');
  }

  static Future<TransferModel> accept(String codigo) async {
    final response = await http
        .post(
          Uri.parse('${ApiConfig.transfers}/accept'),
          headers: await _getHeaders(),
          body: jsonEncode({'codigo': codigo.trim()}),
        )
        .timeout(const Duration(seconds: 20));
    final body = await _decode(response);
    if (response.statusCode == 200) return TransferModel.fromJson(body as Map<String, dynamic>);
    throw _error(body, 'No se pudo aceptar la transferencia');
  }

  static Future<TransferModel> reject(int idtransferencia) =>
      _accion(idtransferencia, 'reject', 'No se pudo rechazar la transferencia');

  static Future<TransferModel> cancel(int idtransferencia) =>
      _accion(idtransferencia, 'cancel', 'No se pudo cancelar la transferencia');

  static Future<TransferModel> _accion(int id, String accion, String porDefecto) async {
    final response = await http
        .post(Uri.parse('${ApiConfig.transfers}/$id/$accion'), headers: await _getHeaders())
        .timeout(const Duration(seconds: 15));
    final body = await _decode(response);
    if (response.statusCode == 200) return TransferModel.fromJson(body as Map<String, dynamic>);
    throw _error(body, porDefecto);
  }
}
