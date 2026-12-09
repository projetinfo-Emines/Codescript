import { Capacitor } from '@capacitor/core';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { BarcodeFormat, BarcodeScanner } from '@capacitor-mlkit/barcode-scanning';
import jsQR from 'jsqr';

export function isNativeMobile(): boolean {
  return Capacitor.isNativePlatform();
}

export async function capturePhotoBlob(): Promise<{ blob: Blob; filename: string } | null> {
  if (isNativeMobile()) {
    const perm = await Camera.requestPermissions({ permissions: ['camera'] });
    if (perm.camera === 'denied') {
      throw new Error("Permission caméra refusée. Autorisez la caméra dans les paramètres Android.");
    }

    const photo = await Camera.getPhoto({
      quality: 90,
      allowEditing: false,
      resultType: CameraResultType.Uri,
      source: CameraSource.Camera,
      correctOrientation: true,
    });

    if (!photo.webPath) return null;
    const response = await fetch(photo.webPath);
    const blob = await response.blob();
    const ext = photo.format || 'jpeg';
    return { blob, filename: `capture_${Date.now()}.${ext}` };
  }

  return pickImageFileInBrowser();
}

export function pickImageFileInBrowser(): Promise<{ blob: Blob; filename: string } | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    let settled = false;

    const finish = (value: { blob: Blob; filename: string } | null) => {
      if (settled) return;
      settled = true;
      resolve(value);
    };

    input.onchange = () => {
      const file = input.files?.[0];
      if (!file) {
        finish(null);
        return;
      }
      finish({ blob: file, filename: file.name || `upload_${Date.now()}.jpg` });
    };

    window.addEventListener(
      'focus',
      () => {
        setTimeout(() => {
          if (!input.files?.length) finish(null);
        }, 400);
      },
      { once: true },
    );

    input.click();
  });
}

export async function scanNativeQrCode(): Promise<string | null> {
  if (!isNativeMobile()) {
    return null;
  }

  const perm = await BarcodeScanner.requestPermissions();
  if (perm.camera !== 'granted' && perm.camera !== 'limited') {
    throw new Error("Permission caméra requise pour scanner le QR code.");
  }

  const { available } = await BarcodeScanner.isGoogleBarcodeScannerModuleAvailable();
  if (!available) {
    await BarcodeScanner.installGoogleBarcodeScannerModule();
  }

  const result = await BarcodeScanner.scan({
    formats: [BarcodeFormat.QrCode],
  });

  const first = result.barcodes?.[0];
  return first?.rawValue?.trim() || null;
}

export async function decodeQrFromImageBlob(blob: Blob): Promise<string | null> {
  const url = URL.createObjectURL(blob);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("Impossible de charger l'image QR."));
      el.src = url;
    });

    const canvas = document.createElement('canvas');
    canvas.width = img.naturalWidth || img.width;
    canvas.height = img.naturalHeight || img.height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    ctx.drawImage(img, 0, 0);
    const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const decoded = jsQR(imageData.data, imageData.width, imageData.height, {
      inversionAttempts: 'attemptBoth',
    });
    return decoded?.data?.trim() || null;
  } finally {
    URL.revokeObjectURL(url);
  }
}
