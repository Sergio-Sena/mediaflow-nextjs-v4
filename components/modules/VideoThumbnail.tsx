'use client'

import { useState, useEffect, useRef } from 'react'
import { Play } from 'lucide-react'

interface VideoThumbnailProps {
  videoUrl: string
  videoKey: string
  alt: string
}

const BUCKET_URL = 'https://mediaflow-uploads-969430605054.s3.amazonaws.com'
const SPRITE_FRAMES = 10
const SPRITE_FRAME_W = 320
const SPRITE_INTERVAL_MS = 400

function getS3ThumbnailUrl(videoKey: string): string {
  const parts = videoKey.split('/')
  if (parts.length >= 3 && parts[0] === 'users') {
    const thumbPath = 'public/thumbnails/' + parts.slice(1).join('/').replace(/\.[^.]+$/, '.jpg')
    return `${BUCKET_URL}/${encodeURIComponent(thumbPath).replace(/%2F/g, '/')}`
  }
  return ''
}

function getS3SpriteUrl(videoKey: string): string {
  const parts = videoKey.split('/')
  if (parts.length >= 3 && parts[0] === 'users') {
    const spritePath = 'public/sprites/' + parts.slice(1).join('/').replace(/\.[^.]+$/, '.jpg')
    return `${BUCKET_URL}/${encodeURIComponent(spritePath).replace(/%2F/g, '/')}`
  }
  return ''
}

export default function VideoThumbnail({ videoUrl, videoKey, alt }: VideoThumbnailProps) {
  const [thumbnail, setThumbnail] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [spriteUrl, setSpriteUrl] = useState<string | null>(null)
  const [hovered, setHovered] = useState(false)
  const [frameIndex, setFrameIndex] = useState(0)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const cached = localStorage.getItem(`thumb_${videoKey}`)
    if (cached) {
      setThumbnail(cached)
      setLoading(false)
      return
    }
    const s3Url = getS3ThumbnailUrl(videoKey)
    if (s3Url) {
      const img = new Image()
      img.onload = () => {
        setThumbnail(s3Url)
        setLoading(false)
        try { localStorage.setItem(`thumb_${videoKey}`, s3Url) } catch {}
      }
      img.onerror = () => generateThumbnail()
      img.src = s3Url
      return
    }
    const timer = setTimeout(() => generateThumbnail(), Math.random() * 1000)
    return () => clearTimeout(timer)
  }, [videoUrl, videoKey])

  // Verificar se sprite existe
  useEffect(() => {
    const url = getS3SpriteUrl(videoKey)
    if (!url) return
    const img = new Image()
    img.onload = () => setSpriteUrl(url)
    img.src = url
  }, [videoKey])

  // Animar frames no hover
  useEffect(() => {
    if (hovered && spriteUrl) {
      setFrameIndex(0)
      intervalRef.current = setInterval(() => {
        setFrameIndex(i => (i + 1) % SPRITE_FRAMES)
      }, SPRITE_INTERVAL_MS)
    } else {
      if (intervalRef.current) clearInterval(intervalRef.current)
      setFrameIndex(0)
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current) }
  }, [hovered, spriteUrl])

  const generateThumbnail = () => {
    const video = videoRef.current
    const canvas = canvasRef.current
    if (!video || !canvas) return

    video.addEventListener('loadeddata', () => { video.currentTime = 1 })
    video.addEventListener('seeked', () => {
      try {
        const ctx = canvas.getContext('2d')
        if (!ctx) return
        canvas.width = video.videoWidth
        canvas.height = video.videoHeight
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
        const dataUrl = canvas.toDataURL('image/jpeg', 0.7)
        try { localStorage.setItem(`thumb_${videoKey}`, dataUrl) } catch {}
        setThumbnail(dataUrl)
        setLoading(false)
      } catch { setLoading(false) }
    })
    video.addEventListener('error', () => setLoading(false))
  }

  return (
    <div
      className="relative w-full h-full"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <video ref={videoRef} src={videoUrl} crossOrigin="anonymous" className="hidden" muted playsInline />
      <canvas ref={canvasRef} className="hidden" />

      {/* Thumbnail base */}
      {thumbnail ? (
        <img src={thumbnail} alt={alt} className="w-full h-full object-cover" />
      ) : loading ? (
        <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-purple-900/30 to-blue-900/30">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-white border-t-transparent" />
        </div>
      ) : (
        <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-purple-900/30 to-blue-900/30">
          <Play className="w-16 h-16 text-white/50" />
        </div>
      )}

      {/* Sprite hover preview */}
      {spriteUrl && (
        <div
          className="absolute inset-0 transition-opacity duration-200"
          style={{
            opacity: hovered ? 1 : 0,
            backgroundImage: `url(${spriteUrl})`,
            backgroundSize: `${SPRITE_FRAMES * 100}% 100%`,
            backgroundPosition: `${(frameIndex / (SPRITE_FRAMES - 1)) * 100}% 0`,
            backgroundRepeat: 'no-repeat',
          }}
        />
      )}
    </div>
  )
}
