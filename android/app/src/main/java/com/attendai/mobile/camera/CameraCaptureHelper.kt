package com.attendai.mobile.camera

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.ByteArrayOutputStream
import java.util.concurrent.Executor
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlin.math.max

/**
 * Captures a single JPEG frame from CameraX ImageCapture, normalizes EXIF rotation
 * so the face is upright, scales to max 960px for fast upload, and returns JPEG bytes.
 */
suspend fun captureUprightJpegBytes(
    imageCapture: ImageCapture,
    executor: Executor,
    maxDimension: Int = 960,
    jpegQuality: Int = 90,
): ByteArray = suspendCancellableCoroutine { cont ->
    imageCapture.takePicture(
        executor,
        object : ImageCapture.OnImageCapturedCallback() {
            override fun onCaptureSuccess(image: ImageProxy) {
                try {
                    val rotation = image.imageInfo.rotationDegrees
                    val buffer = image.planes[0].buffer
                    val rawBytes = ByteArray(buffer.remaining())
                    buffer.get(rawBytes)
                    image.close()

                    val processed = normalizeBitmapJpeg(
                        rawBytes = rawBytes,
                        rotationDegrees = rotation,
                        maxDimension = maxDimension,
                        jpegQuality = jpegQuality,
                    )
                    if (cont.isActive) cont.resume(processed)
                } catch (e: Exception) {
                    image.close()
                    if (cont.isActive) cont.resumeWithException(e)
                }
            }

            override fun onError(exception: ImageCaptureException) {
                if (cont.isActive) cont.resumeWithException(exception)
            }
        },
    )
}

private fun normalizeBitmapJpeg(
    rawBytes: ByteArray,
    rotationDegrees: Int,
    maxDimension: Int,
    jpegQuality: Int,
): ByteArray {
    val decoded = BitmapFactory.decodeByteArray(rawBytes, 0, rawBytes.size)
        ?: return rawBytes

    val longest = max(decoded.width, decoded.height)
    val scale = if (longest > maxDimension) {
        maxDimension.toFloat() / longest.toFloat()
    } else {
        1.0f
    }

    val needsTransform = rotationDegrees != 0 || scale < 0.99f
    val upright = if (needsTransform) {
        val matrix = Matrix().apply {
            if (rotationDegrees != 0) postRotate(rotationDegrees.toFloat())
            if (scale < 0.99f) postScale(scale, scale)
        }
        Bitmap.createBitmap(decoded, 0, 0, decoded.width, decoded.height, matrix, true)
            .also { if (it != decoded) decoded.recycle() }
    } else {
        decoded
    }

    val out = ByteArrayOutputStream()
    upright.compress(Bitmap.CompressFormat.JPEG, jpegQuality, out)
    upright.recycle()
    return out.toByteArray()
}
