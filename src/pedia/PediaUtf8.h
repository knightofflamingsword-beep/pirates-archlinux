#ifndef PEDIA_PEDIAUTF8_H
#define PEDIA_PEDIAUTF8_H
#include "core/String.h"
#include "core/Utf8.h"
namespace PediaUtf8 {
inline uint32_t ToLower(uint32_t c){if(c>='A'&&c<='Z')return c+32;if(c>=0x0410&&c<=0x042F)return c+32;if(c==0x0401)return 0x0451;return c;}
inline uint32_t ToUpper(uint32_t c){if(c>='a'&&c<='z')return c-32;if(c>=0x0430&&c<=0x044F)return c-32;if(c==0x0451)return 0x0401;return c;}
inline uint32_t SortWeight(uint32_t c) { return c == 0x0451 ? 0x0435 * 2 + 1 : c * 2; }
// Russian collation places Ё immediately after Е, although Unicode assigns it a code point before А.
inline int CompareNoCase(const char*a,const char*b,int maxChars=-1){if(!a)a="";if(!b)b="";size_t i=0,j=0,la=strlen(a),lb=strlen(b);int n=0;while((maxChars<0||n<maxChars)&&(i<la||j<lb)){uint32_t x=0,y=0;size_t ni=i,nj=j;bool vx=i<la&&Utf8::DecodeNext(a,la,&ni,&x),vy=j<lb&&Utf8::DecodeNext(b,lb,&nj,&y);if(!vx){x=i<la?(unsigned char)a[i]:0;ni=i+(i<la);}if(!vy){y=j<lb?(unsigned char)b[j]:0;nj=j+(j<lb);}x=SortWeight(ToLower(x));y=SortWeight(ToLower(y));if(x!=y)return x<y?-1:1;i=ni;j=nj;++n;}if(maxChars>=0&&n>=maxChars)return 0;return i==la&&j==lb?0:(i==la?-1:1);}
inline int Count(const String&s){size_t p=0,l=s.Length();int n=0;while(p<l){uint32_t c=0;if(!Utf8::DecodeNext(s.m_chars,l,&p,&c))++p;++n;}return n;}
inline uint32_t CodePointAt(const String&s,int index){if(index<0)return 0;size_t p=0,l=s.Length();int n=0;while(p<l){size_t st=p;uint32_t c=0;if(!Utf8::DecodeNext(s.m_chars,l,&p,&c)){c=(unsigned char)s.m_chars[st];p=st+1;}if(n++==index)return c;}return 0;}
inline String At(const String&s,int index){size_t p=0,l=s.Length();int n=0;while(p<l){size_t st=p;uint32_t c=0;if(!Utf8::DecodeNext(s.m_chars,l,&p,&c))p=st+1;if(n++==index)return String(s.m_chars+st,(int)(p-st));}return "";}
inline String First(const String&s){return At(s,0);}
inline int Find(const String&a,const String&v){for(int i=0;i<Count(a);++i)if(CompareNoCase(At(a,i).m_chars,v.m_chars)==0)return i;return -1;}
// Preserve the original index navigation's wrap behaviour: searching from byte 1
// did not find the first letter, so the first letter remains the wrap target.
inline int NextPageLetterIndex(int index,int count){return count<=0||index<=0?0:(index+1)%count;}
inline void ChangeCase(String*s,bool upper){if(!s)return;String out;size_t p=0,l=s->Length();while(p<l){size_t st=p;uint32_t c=0;if(!Utf8::DecodeNext(s->m_chars,l,&p,&c)){out.Append(s->m_chars+st,1);p=st+1;continue;}char bytes[4];size_t n=0;if(Utf8::Encode(upper?ToUpper(c):ToLower(c),bytes,&n))out.Append(bytes,(int)n);}*s=out;}
inline void MakeUpper(String*s){ChangeCase(s,true);}inline void MakeLower(String*s){ChangeCase(s,false);}
}
#endif
