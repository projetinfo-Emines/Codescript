package ma.um6p.attendance.network

import okhttp3.Interceptor
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*

data class LoginRequest(val identifiant: String, val mot_de_passe: String)
data class LoginResponse(
    val access_token: String,
    val token_type: String,
    val user_id: Int,
    val identifiant: String,
    val role: String,
    val id_formateur: Int?
)

data class QRCheckInRequest(val token_qr: String, val id_formation: Int?)
data class BadgeCheckInRequest(val matricule: String, val id_formation: Int?)
data class CheckInResult(
    val success: Boolean,
    val message: String,
    val scan_type: String,
    val alert_type: String
)

interface ApiService {
    @POST("auth/login")
    suspend fun login(@Body req: LoginRequest): Response<LoginResponse>

    @POST("pointages/checkin-qr")
    suspend fun checkInQR(@Body req: QRCheckInRequest): Response<CheckInResult>

    @POST("pointages/checkin-badge")
    suspend fun checkInBadge(@Body req: BadgeCheckInRequest): Response<CheckInResult>

    @Multipart
    @POST("vision/badge-scan")
    suspend fun scanBadgeOCR(
        @Part file: MultipartBody.Part,
        @Part("id_formation") idFormation: RequestBody?
    ): Response<Map<String, Any>>

    @Multipart
    @POST("vision/sheet-scan")
    suspend fun scanSheetOCR(
        @Part file: MultipartBody.Part,
        @Part("id_formation") idFormation: RequestBody
    ): Response<Map<String, Any>>
}

class AuthInterceptor(private var token: String? = null) : Interceptor {
    fun setToken(newToken: String) {
        token = newToken
    }

    override fun intercept(chain: Interceptor.Chain): okhttp3.Response {
        val requestBuilder = chain.request().newBuilder()
        token?.let {
            requestBuilder.addHeader("Authorization", "Bearer $it")
        }
        return chain.proceed(requestBuilder.build())
    }
}

object NetworkClient {
    private const val BASE_URL = "http://10.0.2.2:8000/api/" // Standard Android Emulator to host loopback
    val authInterceptor = AuthInterceptor()

    private val okHttpClient = OkHttpClient.Builder()
        .addInterceptor(authInterceptor)
        .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BODY })
        .build()

    val apiService: ApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApiService::class.java)
    }
}
