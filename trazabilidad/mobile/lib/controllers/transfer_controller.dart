import 'package:flutter/foundation.dart';
import '../models/transfer_model.dart';
import 'transfer_service.dart';

String _mensaje(Object e) => e.toString().replaceFirst('Exception: ', '');

/// CU-043: transferir mi dispositivo / recibir uno con un código.
class TransferController extends ChangeNotifier {
  List<TransferModel> transfers = [];
  List<OwnedDeviceModel> devices = [];
  bool isLoading = false;
  String? errorMessage;

  bool isWorking = false; // creando / aceptando / cancelando
  String? actionError; // error de la última acción (se muestra en el formulario)

  Future<void> load() async {
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      final results = await Future.wait([TransferService.fetchMine(), TransferService.fetchMyDevices()]);
      transfers = results[0] as List<TransferModel>;
      devices = results[1] as List<OwnedDeviceModel>;
    } catch (e) {
      errorMessage = _mensaje(e);
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  Future<TransferModel?> create(int idunidad, {String? nota}) async {
    return _run(() async {
      final t = await TransferService.create(idunidad, nota: nota);
      await load();
      return t;
    });
  }

  Future<TransferPreviewModel?> preview(String codigo) => _run(() => TransferService.previewByCode(codigo));

  Future<TransferModel?> accept(String codigo) async {
    return _run(() async {
      final t = await TransferService.accept(codigo);
      await load();
      return t;
    });
  }

  Future<TransferModel?> reject(int idtransferencia) async {
    return _run(() async {
      final t = await TransferService.reject(idtransferencia);
      await load();
      return t;
    });
  }

  Future<TransferModel?> cancel(int idtransferencia) async {
    return _run(() async {
      final t = await TransferService.cancel(idtransferencia);
      await load();
      return t;
    });
  }

  Future<T?> _run<T>(Future<T> Function() accion) async {
    isWorking = true;
    actionError = null;
    notifyListeners();
    try {
      return await accion();
    } catch (e) {
      actionError = _mensaje(e);
      return null;
    } finally {
      isWorking = false;
      notifyListeners();
    }
  }

  void clearActionError() {
    actionError = null;
    notifyListeners();
  }
}
