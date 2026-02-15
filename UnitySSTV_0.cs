using UnityEngine;
using System;
using System.Collections.Generic;
using System.IO;

public class SSTVScottie1Full : MonoBehaviour
{
    const int WIDTH = 320;
    const int HEIGHT = 256;

    const float SAMPLE_RATE = 44100f;

    // Scottie1 timing
    const float PIXEL_DURATION = 0.138242f;  // 0.13824f;

    const float SYNC_FREQ = 1200f;
    const float SEP_FREQ = 1500f;

    const float FREQ_MIN = 1500f;
    const float FREQ_MAX = 2300f;

    float phase = 0f;

    void Start()
    {
        int[] image = GenerateTestImage();
        AudioClip clip = GenerateFullSSTV(image);

        SaveTestImage(image);

        var src = gameObject.AddComponent<AudioSource>();
        src.clip = clip;
        src.Play();
    }

    AudioClip GenerateFullSSTV(int[] image)
    {
        List<float> buffer = new List<float>();

        AddVOX(buffer);
        AddCalibrationHeader(buffer);
        AddVIS(buffer);
        AddImageData(buffer, image);

        AudioClip clip = AudioClip.Create(
            "SSTV_Scottie1_Full",
            buffer.Count,
            1,
            (int)SAMPLE_RATE,
            false);

        clip.SetData(buffer.ToArray(), 0);
        return clip;
    }

    void AddVOX(List<float> buffer)
    {
        AddTone(buffer, 1900f, 0.1f);
        AddTone(buffer, 1500f, 0.1f);

        AddTone(buffer, 1900f, 0.1f);
        AddTone(buffer, 1500f, 0.1f);

        AddTone(buffer, 2300f, 0.1f);
        AddTone(buffer, 1500f, 0.1f);

        AddTone(buffer, 2300f, 0.1f);
        AddTone(buffer, 1500f, 0.1f);
    }

    void AddCalibrationHeader(List<float> buffer)
    {
        AddTone(buffer, 1900f, 0.3f);
        AddTone(buffer, 1200f, 0.01f);
        AddTone(buffer, 1900f, 0.3f);
    }

    void AddVIS(List<float> buffer)
    {
        AddTone(buffer, 1200f, 0.03f); // Start bit

        // VIS (Scottie 1)
        AddTone(buffer, 1300.0f, 0.03f);
        AddTone(buffer, 1300.0f, 0.03f);
        AddTone(buffer, 1100.0f, 0.03f);
        AddTone(buffer, 1100.0f, 0.03f);
        AddTone(buffer, 1100.0f, 0.03f);
        AddTone(buffer, 1100.0f, 0.03f);
        AddTone(buffer, 1300.0f, 0.03f);
        AddTone(buffer, 1300.0f, 0.03f);

        AddTone(buffer, 1200f, 0.03f); // Stop bit
    }


    void AddImageData(List<float> buffer, int[] image)
    {
        int colorSamples = Mathf.RoundToInt(PIXEL_DURATION * SAMPLE_RATE); // 138.24ms固定
        float inv255 = 1f / 255f;

        for (int y = 0; y < HEIGHT; y++)
        {
            if (y == 0)
                AddFixedTone(buffer, 1200f, 0.009f);

            AddFixedTone(buffer, 1500f, 0.0015f);
            AddColorScan(buffer, image, y, 0, colorSamples, inv255); // G

            AddFixedTone(buffer, 1500f, 0.0015f);
            AddColorScan(buffer, image, y, 1, colorSamples, inv255); // B

            //AddFixedTone(buffer, 1200f, 0.0090362f);    // 0.009f
            if (y % 2 == 0)
            {
                AddFixedTone(buffer, 1200f, 0.0090363f);
            }
            else
            {
                AddFixedTone(buffer, 1200f, 0.0090362f);
            }

            AddFixedTone(buffer, 1500f, 0.0015f);
            AddColorScan(buffer, image, y, 2, colorSamples, inv255); // R
        }
    }

    void AddColorScan(List<float> buffer, int[] image, int y, int channel, int totalSamples, float inv255)
    {
        int baseSamplesPerPixel = totalSamples / WIDTH;
        int remainder = totalSamples % WIDTH;

        for (int x = 0; x < WIDTH; x++)
        {
            int samples = baseSamplesPerPixel;
            if (x < remainder)
                samples++; // 余り分配

            int index = (y * WIDTH + x) * 3 + channel;
            float value = image[index];
            float freq = FREQ_MIN + (value * inv255) * (FREQ_MAX - FREQ_MIN);

            AddSamples(buffer, freq, samples);
        }
    }

    void AddFixedTone(List<float> buffer, float frequency, float duration)
    {
        int samples = Mathf.RoundToInt(duration * SAMPLE_RATE);
        AddSamples(buffer, frequency, samples);
    }

    void AddSamples(List<float> buffer, float frequency, int samples)
    {
        double phaseInc = 2.0 * Math.PI * frequency / SAMPLE_RATE;

        for (int i = 0; i < samples; i++)
        {
            buffer.Add((float)Math.Sin(phase));
            phase += (float)phaseInc;

            if (phase > Math.PI * 2)
                phase -= (float)(Math.PI * 2);
        }
    }


    void AddTone(List<float> buffer, float frequency, float duration)
    {
        int samples = Mathf.CeilToInt(duration * SAMPLE_RATE);

        for (int i = 0; i < samples; i++)
        {
            buffer.Add(Mathf.Sin(phase));
            phase += 2f * Mathf.PI * frequency / SAMPLE_RATE;

            if (phase > Mathf.PI * 2f)
                phase -= Mathf.PI * 2f;
        }
    }

    int[] GenerateTestImage()
    {
        int[] img = new int[WIDTH * HEIGHT * 3];

        for (int y = 0; y < HEIGHT; y++)
        {
            for (int x = 0; x < WIDTH; x++)
            {
                int i = (y * WIDTH + x) * 3;
                img[i + 0] = (x * 255) / WIDTH;   // G
                img[i + 1] = (y * 255) / HEIGHT;  // B
                img[i + 2] = 128;                 // R
            }
        }

        return img;
    }








    void SaveTestImage(int[] image)
    {
        Texture2D tex = new Texture2D(WIDTH, HEIGHT, TextureFormat.RGB24, false);

        Color32[] pixels = new Color32[WIDTH * HEIGHT];

        for (int y = 0; y < HEIGHT; y++)
        {
            for (int x = 0; x < WIDTH; x++)
            {
                int i = (y * WIDTH + x) * 3;

                byte g = (byte)image[i + 0];
                byte b = (byte)image[i + 1];
                byte r = (byte)image[i + 2];

                // GBR → RGB に並び替え
                pixels[y * WIDTH + x] = new Color32(r, g, b, 255);
            }
        }

        tex.SetPixels32(pixels);
        tex.Apply();

        byte[] png = tex.EncodeToPNG();

        string path = Path.Combine(Application.dataPath, "GeneratedTestImage.png");
        File.WriteAllBytes(path, png);

        Debug.Log("Saved to: " + path);
    }
}
