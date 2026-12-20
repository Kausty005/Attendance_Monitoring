package com.attendai.mobile.data.remote

import com.attendai.mobile.data.model.AttendanceSessionDetailOut
import com.attendai.mobile.data.model.BiometricMetricsResponse
import com.attendai.mobile.data.model.ChallengeCreateRequest
import com.attendai.mobile.data.model.ChallengeResponse
import com.attendai.mobile.data.model.ClassAttendanceSummaryOut
import com.attendai.mobile.data.model.ClassroomCreate
import com.attendai.mobile.data.model.ClassroomOut
import com.attendai.mobile.data.model.DashboardMetricsOut
import com.attendai.mobile.data.model.HealthResponse
import com.attendai.mobile.data.model.LoginRequest
import com.attendai.mobile.data.model.LoginResponse
import com.attendai.mobile.data.model.ReferenceUploadResponse
import com.attendai.mobile.data.model.StudentCreate
import com.attendai.mobile.data.model.StudentOut
import com.attendai.mobile.data.model.VerificationLogItem
import com.attendai.mobile.data.model.Verify1To1Response
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody
import okhttp3.logging.HttpLoggingInterceptor
import org.json.JSONObject
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import java.util.concurrent.TimeUnit

interface AttendAiApi {
    @GET("/health")
    suspend fun health(): HealthResponse

    @POST("/api/v1/auth/login")
    suspend fun login(@Body body: LoginRequest): LoginResponse

    @GET("/api/v1/classes")
    suspend fun getClasses(): List<ClassroomOut>

    @POST("/api/v1/classes")
    suspend fun createClass(@Body body: ClassroomCreate): ClassroomOut

    @GET("/api/v1/students")
    suspend fun getStudents(
        @Query("class_id") classId: String? = null,
        @Query("status_filter") statusFilter: String? = "active",
    ): List<StudentOut>

    @POST("/api/v1/students")
    suspend fun createStudent(@Body body: StudentCreate): StudentOut

    @Multipart
    @POST("/api/v1/students/{studentId}/reference-images")
    suspend fun uploadReferenceImages(
        @Path("studentId") studentId: String,
        @Part("consent_confirmed") consentConfirmed: RequestBody,
        @Part files: List<MultipartBody.Part>,
    ): ReferenceUploadResponse

    @POST("/api/v1/verify/challenge")
    suspend fun createChallenge(@Body body: ChallengeCreateRequest): ChallengeResponse

    @Multipart
    @POST("/api/v1/verify/1to1")
    suspend fun verify1To1(
        @Part("class_id") classId: RequestBody?,
        @Part("student_id") studentId: RequestBody?,
        @Part("roll_number") rollNumber: RequestBody?,
        @Part("challenge_id") challengeId: RequestBody,
        @Part("session_id") sessionId: RequestBody?,
        @Part("mirrored") mirrored: RequestBody,
        @Part frames: List<MultipartBody.Part>,
    ): Verify1To1Response

    @Multipart
    @POST("/api/v1/capture/photo")
    suspend fun captureClassroomPhoto(
        @Part("class_id") classId: RequestBody,
        @Part photos: List<MultipartBody.Part>,
    ): AttendanceSessionDetailOut

    @GET("/api/v1/reports/dashboard")
    suspend fun getDashboard(): DashboardMetricsOut

    @GET("/api/v1/reports/class-summary")
    suspend fun getClassSummary(
        @Query("class_id") classId: String? = null,
    ): ClassAttendanceSummaryOut

    @GET("/api/v1/verify/metrics")
    suspend fun getVerifyMetrics(): BiometricMetricsResponse

    @GET("/api/v1/verify/logs")
    suspend fun getVerifyLogs(
        @Query("class_id") classId: String? = null,
        @Query("limit") limit: Int = 25,
    ): List<VerificationLogItem>
}

object ApiClientFactory {
    fun create(baseUrl: String, tokenProvider: () -> String?): AttendAiApi {
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        val client = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val original = chain.request()
                val token = tokenProvider()
                val req = if (!token.isNullOrBlank()) {
                    original.newBuilder()
                        .header("Authorization", "Bearer $token")
                        .build()
                } else {
                    original
                }
                chain.proceed(req)
            }
            .addInterceptor(logging)
            .build()

        val normalized = baseUrl.trimEnd('/') + "/"
        return Retrofit.Builder()
            .baseUrl(normalized)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(AttendAiApi::class.java)
    }

    fun extractErrorMessage(err: Throwable): String {
        if (err is HttpException) {
            val raw = err.response()?.errorBody()?.string()
            if (!raw.isNullOrBlank()) {
                try {
                    val obj = JSONObject(raw)
                    val detail = obj.optString("detail")
                    if (detail.isNotBlank()) return detail
                } catch (_: Exception) {
                }
                return "HTTP ${err.code()}: $raw"
            }
            return "HTTP ${err.code()}: ${err.message()}"
        }
        return err.localizedMessage ?: "Network request failed."
    }
}
