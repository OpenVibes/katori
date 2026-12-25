package com.openvibes.katori.ui

import android.content.Context
import android.graphics.Bitmap
import android.util.Size
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.view.CameraController
import androidx.camera.view.LifecycleCameraController
import androidx.camera.view.PreviewView
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.logic.Codes
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors

/** What the camera screen looks through: the phone's camera, or a file in debug builds and tests. */
interface Eye {
    @Composable fun Finder(modifier: Modifier)

    /** Writes a photo to [to], then says whether it worked, on the main thread. */
    fun shoot(to: File, done: (Boolean) -> Unit)
    fun close() {}
}

/** CameraX. Photos come at about 2048 px, which is all the server keeps, so they are small and quick to save. */
class CameraEye(private val context: Context, owner: LifecycleOwner, onCode: ((String) -> Unit)? = null) : Eye {
    private val reader = Executors.newSingleThreadExecutor()
    private val controller = LifecycleCameraController(context).apply {
        cameraSelector = CameraSelector.DEFAULT_BACK_CAMERA
        if (onCode == null) {
            setEnabledUseCases(CameraController.IMAGE_CAPTURE)
            imageCaptureMode = ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY
            imageCaptureResolutionSelector = sized(2048, 1536)
        } else {
            setEnabledUseCases(CameraController.IMAGE_ANALYSIS)
            imageAnalysisBackpressureStrategy = ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST
            imageAnalysisResolutionSelector = sized(1280, 960)
            setImageAnalysisAnalyzer(reader) { frame ->
                frame.use {
                    val light = it.planes[0]
                    val bytes = ByteArray(light.buffer.remaining()).also(light.buffer::get)
                    Codes.read(bytes, light.rowStride, it.width, it.height)?.let { code -> ContextCompat.getMainExecutor(context).execute { onCode(code) } }
                }
            }
        }
        bindToLifecycle(owner)
    }

    private fun sized(w: Int, h: Int) = ResolutionSelector.Builder()
        .setResolutionStrategy(ResolutionStrategy(Size(w, h), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)).build()

    @Composable
    override fun Finder(modifier: Modifier) = AndroidView({ c ->
        PreviewView(c).apply {
            // Drawn inside the page: the faster surface reaches past its box and over the words under it.
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER
            controller = this@CameraEye.controller
        }
    }, modifier.clipToBounds())

    override fun shoot(to: File, done: (Boolean) -> Unit) = try {
        controller.takePicture(ImageCapture.OutputFileOptions.Builder(to).build(), ContextCompat.getMainExecutor(context), object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(output: ImageCapture.OutputFileResults) = done(true)
            override fun onError(e: ImageCaptureException) = done(false)
        })
    } catch (_: IllegalStateException) {
        done(false)          // the camera isn't ready, or another app holds it
    }

    override fun close() {
        controller.unbind()
        reader.shutdown()
    }
}

/** A file instead of the camera. */
class FileEye(private val file: File) : Eye {
    @Composable
    override fun Finder(modifier: Modifier) {
        var picture by remember { mutableStateOf<Bitmap?>(null) }
        LaunchedEffect(file) { picture = withContext(Dispatchers.IO) { Pictures.read(file, 1200) } }
        Shown(picture, null, modifier)
    }

    override fun shoot(to: File, done: (Boolean) -> Unit) = done(try {
        file.copyTo(to, overwrite = true)
        true
    } catch (_: IOException) {
        false
    })
}

/** Keeps an eye open while the screen is there. */
@Composable
fun rememberEye(key: Any?, make: () -> Eye): Eye {
    val eye = remember(key) { make() }
    DisposableEffect(eye) { onDispose { eye.close() } }
    return eye
}
